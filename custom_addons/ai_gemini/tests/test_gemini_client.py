# -*- coding: utf-8 -*-

import unittest
from unittest.mock import patch, MagicMock
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError, ValidationError


class TestGeminiClient(TransactionCase):
    
    def setUp(self):
        super().setUp()
        self.GeminiClient = self.env['gemini.client']
        
        # Create a test client
        self.test_client = self.GeminiClient.create({
            'name': 'Test Gemini Client',
            'api_key': 'test_api_key_123',
            'model_name': 'gemini-1.5-flash',
            'max_tokens': 500,
            'temperature': 0.5,
        })

    def test_client_creation(self):
        """Test basic client creation and validation"""
        self.assertTrue(self.test_client.id)
        self.assertEqual(self.test_client.name, 'Test Gemini Client')
        self.assertEqual(self.test_client.model_name, 'gemini-1.5-flash')
        self.assertEqual(self.test_client.max_tokens, 500)
        self.assertEqual(self.test_client.temperature, 0.5)

    def test_temperature_validation(self):
        """Test temperature validation constraints"""
        with self.assertRaises(ValidationError):
            self.GeminiClient.create({
                'name': 'Invalid Client',
                'api_key': 'test_key',
                'temperature': 1.5,  # Invalid: > 1.0
            })
        
        with self.assertRaises(ValidationError):
            self.GeminiClient.create({
                'name': 'Invalid Client',
                'api_key': 'test_key',
                'temperature': -0.1,  # Invalid: < 0.0
            })

    def test_max_tokens_validation(self):
        """Test max tokens validation"""
        with self.assertRaises(ValidationError):
            self.GeminiClient.create({
                'name': 'Invalid Client',
                'api_key': 'test_key',
                'max_tokens': 0,  # Invalid: <= 0
            })

    def test_get_api_key(self):
        """Test API key retrieval"""
        api_key = self.test_client._get_api_key()
        self.assertEqual(api_key, 'test_api_key_123')

    def test_get_api_key_from_system_params(self):
        """Test API key fallback to system parameters"""
        # Create client without API key
        client_no_key = self.GeminiClient.create({
            'name': 'No Key Client',
            'api_key': False,
        })
        
        # Set system parameter
        self.env['ir.config_parameter'].sudo().set_param('ai_gemini.api_key', 'system_api_key')
        
        api_key = client_no_key._get_api_key()
        self.assertEqual(api_key, 'system_api_key')

    def test_get_api_key_no_key_error(self):
        """Test error when no API key is available"""
        client_no_key = self.GeminiClient.create({
            'name': 'No Key Client',
            'api_key': False,
        })
        
        # Ensure no system parameter
        self.env['ir.config_parameter'].sudo().set_param('ai_gemini.api_key', False)
        
        with self.assertRaises(UserError):
            client_no_key._get_api_key()

    @patch('custom_addons.ai_gemini.models.gemini_client.genai')
    def test_configure_client_no_library(self, mock_genai):
        """Test error when google-generativeai library is not available"""
        # Simulate library not available
        with patch('custom_addons.ai_gemini.models.gemini_client.genai', None):
            with self.assertRaises(UserError):
                self.test_client._configure_client()

    @patch('custom_addons.ai_gemini.models.gemini_client.genai')
    def test_configure_client_success(self, mock_genai):
        """Test successful client configuration"""
        mock_genai.configure = MagicMock()
        
        safety_settings = self.test_client._configure_client()
        
        # Verify genai.configure was called with API key
        mock_genai.configure.assert_called_once_with(api_key='test_api_key_123')
        
        # Verify safety settings are returned
        self.assertIsInstance(safety_settings, dict)

    def test_ask_empty_prompt(self):
        """Test error handling for empty prompts"""
        with self.assertRaises(UserError):
            self.test_client.ask('')
        
        with self.assertRaises(UserError):
            self.test_client.ask('   ')  # Only whitespace

    @patch('custom_addons.ai_gemini.models.gemini_client.genai')
    def test_ask_safe_fallback(self, mock_genai):
        """Test ask_safe method with fallback response"""
        # Mock an error in the ask method
        with patch.object(self.test_client, 'ask', side_effect=Exception('API Error')):
            result = self.test_client.ask_safe('test prompt', fallback_response='Fallback response')
            self.assertEqual(result, 'Fallback response')
        
        # Test with default fallback
        with patch.object(self.test_client, 'ask', side_effect=Exception('API Error')):
            result = self.test_client.ask_safe('test prompt')
            self.assertIn('unavailable', result.lower())

    def test_get_default_client(self):
        """Test getting default active client"""
        # Make test client active
        self.test_client.active = True
        
        default_client = self.GeminiClient.get_default_client()
        self.assertEqual(default_client, self.test_client)

    def test_get_default_client_no_active(self):
        """Test error when no active client exists"""
        # Deactivate all clients
        self.GeminiClient.search([]).write({'active': False})
        
        with self.assertRaises(UserError):
            self.GeminiClient.get_default_client()

    def test_reset_statistics(self):
        """Test resetting usage statistics"""
        # Set some statistics
        self.test_client.write({
            'total_requests': 10,
            'successful_requests': 8,
            'failed_requests': 2,
        })
        
        # Reset statistics
        result = self.test_client.action_reset_statistics()
        
        # Verify statistics are reset
        self.assertEqual(self.test_client.total_requests, 0)
        self.assertEqual(self.test_client.successful_requests, 0)
        self.assertEqual(self.test_client.failed_requests, 0)
        
        # Verify return value
        self.assertIn('type', result)
        self.assertEqual(result['type'], 'ir.actions.client')

    def test_format_context(self):
        """Test context formatting for prompts"""
        # Test with dictionary context
        context = {'user': 'John', 'action': 'create_order'}
        formatted = self.test_client._format_context(context)
        self.assertIn('user: John', formatted)
        self.assertIn('action: create_order', formatted)
        
        # Test with string context
        context_str = "Simple string context"
        formatted = self.test_client._format_context(context_str)
        self.assertEqual(formatted, context_str)
        
        # Test with None context
        formatted = self.test_client._format_context(None)
        self.assertEqual(formatted, "")

    def test_handle_api_error_authentication(self):
        """Test API error handling for authentication errors"""
        auth_error = Exception('API_KEY_INVALID')
        gemini_error = self.test_client._handle_api_error(auth_error)
        
        self.assertEqual(gemini_error.error_code, 'AUTHENTICATION_ERROR')
        self.assertFalse(gemini_error.is_retryable)

    def test_handle_api_error_rate_limit(self):
        """Test API error handling for rate limit errors"""
        rate_error = Exception('quota exceeded')
        gemini_error = self.test_client._handle_api_error(rate_error)
        
        self.assertEqual(gemini_error.error_code, 'RATE_LIMIT_EXCEEDED')
        self.assertTrue(gemini_error.is_retryable)
        self.assertEqual(gemini_error.retry_after, 60)

    def test_handle_api_error_network(self):
        """Test API error handling for network errors"""
        network_error = Exception('connection timeout')
        gemini_error = self.test_client._handle_api_error(network_error)
        
        self.assertEqual(gemini_error.error_code, 'NETWORK_ERROR')
        self.assertTrue(gemini_error.is_retryable)

    def test_validate_and_sanitize_response_empty(self):
        """Test response validation for empty responses"""
        from custom_addons.ai_gemini.models.gemini_client import GeminiAPIError
        
        with self.assertRaises(GeminiAPIError):
            self.test_client._validate_and_sanitize_response(None)

    def test_validate_and_sanitize_response_safety_blocked(self):
        """Test response validation for safety-blocked responses"""
        from custom_addons.ai_gemini.models.gemini_client import GeminiAPIError
        
        # Mock a safety-blocked response
        mock_response = MagicMock()
        mock_response.candidates = [MagicMock()]
        mock_response.candidates[0].finish_reason.name = 'SAFETY'
        
        with self.assertRaises(GeminiAPIError) as context:
            self.test_client._validate_and_sanitize_response(mock_response)
        
        self.assertEqual(context.exception.error_code, 'SAFETY_BLOCKED')

    def test_validate_and_sanitize_response_success(self):
        """Test successful response validation and sanitization"""
        # Mock a successful response
        mock_response = MagicMock()
        mock_response.text = "This is a valid response from Gemini"
        
        result = self.test_client._validate_and_sanitize_response(mock_response)
        self.assertEqual(result, "This is a valid response from Gemini")

    def test_validate_and_sanitize_response_truncation(self):
        """Test response truncation for very long responses"""
        # Mock a very long response
        mock_response = MagicMock()
        mock_response.text = "A" * 60000  # Very long response
        
        result = self.test_client._validate_and_sanitize_response(mock_response)
        self.assertTrue(len(result) <= 50020)  # 50000 + truncation message
        self.assertIn('truncated', result.lower())

    def test_validate_and_sanitize_response_harmful_content(self):
        """Test filtering of potentially harmful content"""
        # Mock a response with potentially harmful content
        mock_response = MagicMock()
        mock_response.text = "Click here: <script>alert('xss')</script>"
        
        result = self.test_client._validate_and_sanitize_response(mock_response)
        self.assertIn('harmful content', result.lower())
        self.assertNotIn('<script>', result)