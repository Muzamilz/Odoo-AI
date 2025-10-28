# -*- coding: utf-8 -*-

import logging
import time
import json
import random
from functools import wraps
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

try:
    import google.generativeai as genai
    from google.generativeai.types import HarmCategory, HarmBlockThreshold
    from google.api_core import exceptions as google_exceptions
except ImportError:
    genai = None
    google_exceptions = None

_logger = logging.getLogger(__name__)


class GeminiAPIError(Exception):
    """Custom exception for Gemini API errors"""
    def __init__(self, message, error_code=None, retry_after=None, is_retryable=False):
        self.message = message
        self.error_code = error_code
        self.retry_after = retry_after
        self.is_retryable = is_retryable
        super().__init__(self.message)


def retry_on_failure(max_attempts=3, base_delay=1, max_delay=60, backoff_factor=2):
    """
    Decorator for implementing exponential backoff retry logic
    
    Args:
        max_attempts (int): Maximum number of retry attempts
        base_delay (float): Base delay in seconds
        max_delay (float): Maximum delay in seconds
        backoff_factor (float): Multiplier for exponential backoff
    """
    def decorator(func):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            last_exception = None
            
            for attempt in range(max_attempts):
                try:
                    return func(self, *args, **kwargs)
                except GeminiAPIError as e:
                    last_exception = e
                    
                    if not e.is_retryable or attempt == max_attempts - 1:
                        raise e
                    
                    # Calculate delay with exponential backoff and jitter
                    delay = min(base_delay * (backoff_factor ** attempt), max_delay)
                    jitter = random.uniform(0, 0.1) * delay  # Add up to 10% jitter
                    total_delay = delay + jitter
                    
                    if e.retry_after:
                        total_delay = max(total_delay, e.retry_after)
                    
                    _logger.warning(f'Attempt {attempt + 1} failed: {e.message}. Retrying in {total_delay:.2f} seconds...')
                    time.sleep(total_delay)
                    
                except Exception as e:
                    last_exception = e
                    if attempt == max_attempts - 1:
                        raise GeminiAPIError(f'Unexpected error: {str(e)}', is_retryable=False)
                    
                    # For unexpected errors, use shorter delay
                    delay = min(base_delay * (backoff_factor ** attempt), 10)
                    _logger.warning(f'Unexpected error on attempt {attempt + 1}: {str(e)}. Retrying in {delay} seconds...')
                    time.sleep(delay)
            
            # This should never be reached, but just in case
            raise last_exception
        return wrapper
    return decorator


class GeminiClient(models.Model):
    _name = 'gemini.client'
    _description = 'Gemini AI Client'
    _rec_name = 'name'

    name = fields.Char('Client Name', required=True, default='Default Gemini Client')
    api_key = fields.Char('API Key', required=True, help='Google Gemini API Key')
    model_name = fields.Selection([
        ('gemini-1.5-flash', 'Gemini 1.5 Flash'),
        ('gemini-1.5-pro', 'Gemini 1.5 Pro'),
    ], string='Model', default='gemini-1.5-flash', required=True)
    max_tokens = fields.Integer('Max Tokens', default=1000, help='Maximum number of tokens in response')
    temperature = fields.Float('Temperature', default=0.7, help='Controls randomness (0.0-1.0)')
    active = fields.Boolean('Active', default=True)
    last_used = fields.Datetime('Last Used', readonly=True)
    total_requests = fields.Integer('Total Requests', default=0, readonly=True)
    successful_requests = fields.Integer('Successful Requests', default=0, readonly=True)
    failed_requests = fields.Integer('Failed Requests', default=0, readonly=True)

    @api.constrains('temperature')
    def _check_temperature(self):
        for record in self:
            if not (0.0 <= record.temperature <= 1.0):
                raise ValidationError(_('Temperature must be between 0.0 and 1.0'))

    @api.constrains('max_tokens')
    def _check_max_tokens(self):
        for record in self:
            if record.max_tokens <= 0:
                raise ValidationError(_('Max tokens must be greater than 0'))

    def _get_api_key(self):
        """Get API key from system parameters or model field"""
        self.ensure_one()
        if self.api_key:
            return self.api_key
        
        # Fallback to system parameter
        api_key = self.env['ir.config_parameter'].sudo().get_param('ai_gemini.api_key')
        if not api_key:
            raise UserError(_('No Gemini API key configured. Please set it in the client configuration or system parameters.'))
        return api_key

    def _configure_client(self):
        """Configure the Gemini client with API key and safety settings"""
        if not genai:
            raise UserError(_('google-generativeai library is not installed. Please install it using: pip install google-generativeai'))
        
        api_key = self._get_api_key()
        genai.configure(api_key=api_key)
        
        # Configure safety settings to be more permissive for business use
        safety_settings = {
            HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
        }
        
        return safety_settings

    def _get_model(self):
        """Get the configured Gemini model"""
        safety_settings = self._configure_client()
        
        generation_config = {
            'temperature': self.temperature,
            'max_output_tokens': self.max_tokens,
        }
        
        model = genai.GenerativeModel(
            model_name=self.model_name,
            generation_config=generation_config,
            safety_settings=safety_settings
        )
        
        return model

    def _handle_api_error(self, error):
        """
        Handle and classify API errors for appropriate retry logic
        
        Args:
            error: The exception raised by the API call
            
        Returns:
            GeminiAPIError: Classified error with retry information
        """
        error_msg = str(error)
        error_lower = error_msg.lower()
        
        # Authentication errors - not retryable
        if ('api_key_invalid' in error_lower or 
            'authentication' in error_lower or 
            'unauthorized' in error_lower or
            'invalid_api_key' in error_lower):
            return GeminiAPIError(
                'Invalid API key. Please check your Gemini API configuration.',
                error_code='AUTHENTICATION_ERROR',
                is_retryable=False
            )
        
        # Rate limiting errors - retryable with delay
        if ('quota' in error_lower or 
            'rate limit' in error_lower or 
            'too many requests' in error_lower or
            'resource_exhausted' in error_lower):
            retry_after = 60  # Default to 60 seconds
            # Try to extract retry-after header if available
            if hasattr(error, 'retry_after_seconds'):
                retry_after = error.retry_after_seconds
            return GeminiAPIError(
                'API quota exceeded. Please try again later.',
                error_code='RATE_LIMIT_EXCEEDED',
                retry_after=retry_after,
                is_retryable=True
            )
        
        # Network/connection errors - retryable
        if ('network' in error_lower or 
            'connection' in error_lower or 
            'timeout' in error_lower or
            'unavailable' in error_lower or
            'deadline_exceeded' in error_lower):
            return GeminiAPIError(
                'Network error. Please check your internet connection and try again.',
                error_code='NETWORK_ERROR',
                is_retryable=True
            )
        
        # Service unavailable - retryable
        if ('service unavailable' in error_lower or 
            'internal error' in error_lower or 
            'server error' in error_lower or
            'internal_error' in error_lower):
            return GeminiAPIError(
                'AI service temporarily unavailable. Please try again later.',
                error_code='SERVICE_UNAVAILABLE',
                is_retryable=True
            )
        
        # Content policy violations - not retryable
        if ('content policy' in error_lower or 
            'safety' in error_lower or 
            'blocked' in error_lower):
            return GeminiAPIError(
                'Content was blocked due to safety policies. Please rephrase your request.',
                error_code='CONTENT_BLOCKED',
                is_retryable=False
            )
        
        # Default to retryable for unknown errors
        return GeminiAPIError(
            f'AI service error: {error_msg}',
            error_code='UNKNOWN_ERROR',
            is_retryable=True
        )

    def _validate_and_sanitize_response(self, response):
        """
        Validate and sanitize API response
        
        Args:
            response: Raw response from Gemini API
            
        Returns:
            str: Sanitized response text
        """
        if not response:
            raise GeminiAPIError('Empty response from API', error_code='EMPTY_RESPONSE', is_retryable=True)
        
        # Check if response was blocked by safety filters
        if (hasattr(response, 'candidates') and response.candidates and 
            hasattr(response.candidates[0], 'finish_reason') and 
            response.candidates[0].finish_reason.name == 'SAFETY'):
            raise GeminiAPIError(
                'Response was blocked due to safety filters. Please rephrase your request.',
                error_code='SAFETY_BLOCKED',
                is_retryable=False
            )
        
        # Extract and validate text
        if not hasattr(response, 'text') or not response.text:
            raise GeminiAPIError('No text content in response', error_code='NO_TEXT_CONTENT', is_retryable=True)
        
        text = response.text.strip()
        
        # Basic sanitization
        if len(text) > 50000:  # Limit response length
            text = text[:50000] + '... [Response truncated]'
            _logger.warning('Response was truncated due to length limit')
        
        # Remove potentially harmful content (basic check)
        if any(pattern in text.lower() for pattern in ['<script', 'javascript:', 'data:text/html']):
            _logger.warning('Potentially harmful content detected in response')
            text = 'Response contained potentially harmful content and was filtered.'
        
        return text

    @retry_on_failure(max_attempts=3, base_delay=1, max_delay=60, backoff_factor=2)
    def ask(self, prompt, context=None):
        """
        Send a prompt to Gemini and get response with retry logic
        
        Args:
            prompt (str): The prompt to send to Gemini
            context (dict, optional): Additional context data
            
        Returns:
            str: The response from Gemini
        """
        self.ensure_one()
        
        if not prompt or not prompt.strip():
            raise UserError(_('Prompt cannot be empty'))
        
        start_time = time.time()
        
        try:
            # Update usage statistics
            self.total_requests += 1
            
            # Get the model
            model = self._get_model()
            
            # Prepare the full prompt with context if provided
            full_prompt = prompt
            if context:
                context_str = self._format_context(context)
                full_prompt = f"Context: {context_str}\n\nQuery: {prompt}"
            
            # Validate prompt length
            if len(full_prompt) > 30000:  # Reasonable limit for prompt length
                raise GeminiAPIError(
                    'Prompt is too long. Please shorten your request.',
                    error_code='PROMPT_TOO_LONG',
                    is_retryable=False
                )
            
            # Generate content
            response = model.generate_content(full_prompt)
            
            # Validate and sanitize response
            result = self._validate_and_sanitize_response(response)
            
            # Update success statistics
            self.successful_requests += 1
            self.last_used = fields.Datetime.now()
            
            # Log the interaction
            self._log_interaction(prompt, result, time.time() - start_time, 'success', context)
            
            return result
                
        except GeminiAPIError:
            # Re-raise our custom errors (they will be handled by retry decorator)
            self.failed_requests += 1
            raise
        except Exception as e:
            # Handle unexpected errors
            self.failed_requests += 1
            error_msg = str(e)
            _logger.error(f'Unexpected Gemini API error: {error_msg}')
            
            # Log the error
            self._log_interaction(prompt, None, time.time() - start_time, 'error', context, error_msg)
            
            # Convert to our custom error type
            gemini_error = self._handle_api_error(e)
            raise gemini_error

    def ask_safe(self, prompt, context=None, fallback_response=None):
        """
        Safe version of ask() that returns fallback response instead of raising exceptions
        
        Args:
            prompt (str): The prompt to send to Gemini
            context (dict, optional): Additional context data
            fallback_response (str, optional): Response to return if API fails
            
        Returns:
            str: The response from Gemini or fallback response
        """
        try:
            return self.ask(prompt, context)
        except Exception as e:
            _logger.warning(f'Gemini API call failed, using fallback: {str(e)}')
            if fallback_response:
                return fallback_response
            return _('AI service is currently unavailable. Please try again later.')

    def _format_context(self, context):
        """Format context data for inclusion in prompt"""
        if not context:
            return ""
        
        if isinstance(context, dict):
            formatted_parts = []
            for key, value in context.items():
                if isinstance(value, (dict, list)):
                    value = json.dumps(value, indent=2)
                formatted_parts.append(f"{key}: {value}")
            return "\n".join(formatted_parts)
        else:
            return str(context)

    def _log_interaction(self, prompt, response, processing_time, status, context=None, error_message=None):
        """Log the interaction for audit purposes"""
        try:
            self.env['ai.event.log'].sudo().create({
                'event_name': 'gemini_api_call',
                'event_data': json.dumps({
                    'prompt': prompt[:500] + '...' if len(prompt) > 500 else prompt,  # Truncate long prompts
                    'context': context,
                    'model': self.model_name,
                    'client_id': self.id,
                }),
                'ai_response': response[:1000] + '...' if response and len(response) > 1000 else response,  # Truncate long responses
                'processing_time': processing_time,
                'status': status,
                'error_message': error_message,
            })
        except Exception as e:
            _logger.error(f'Failed to log AI interaction: {str(e)}')

    def test_connection(self):
        """Test the connection to Gemini API"""
        self.ensure_one()
        
        try:
            response = self.ask("Hello, this is a test message. Please respond with 'Connection successful'.")
            if 'successful' in response.lower() or 'connection' in response.lower():
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Success'),
                        'message': _('Connection to Gemini API is working correctly.'),
                        'type': 'success',
                    }
                }
            else:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Warning'),
                        'message': _('Connection established but response seems unusual: %s') % response,
                        'type': 'warning',
                    }
                }
        except Exception as e:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Error'),
                    'message': _('Connection failed: %s') % str(e),
                    'type': 'danger',
                }
            }

    @api.model
    def get_default_client(self):
        """Get the default active Gemini client"""
        client = self.search([('active', '=', True)], limit=1)
        if not client:
            raise UserError(_('No active Gemini client found. Please configure at least one client.'))
        return client

    def action_reset_statistics(self):
        """Reset usage statistics"""
        self.ensure_one()
        self.write({
            'total_requests': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'last_used': False,
        })
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Statistics have been reset.'),
                'type': 'success',
            }
        }