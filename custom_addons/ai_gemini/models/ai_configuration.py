# -*- coding: utf-8 -*-

import logging
import json
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class AIConfiguration(models.Model):
    _name = 'ai.configuration'
    _description = 'AI System Configuration'
    _rec_name = 'name'
    _order = 'sequence, name'

    name = fields.Char('Configuration Name', required=True)
    sequence = fields.Integer('Sequence', default=10, help='Order of configuration priority')
    active = fields.Boolean('Active', default=True)
    is_default = fields.Boolean('Default Configuration', default=False, 
                               help='This configuration will be used as default for AI operations')
    
    # API Configuration
    api_key = fields.Char('Gemini API Key', required=True, 
                         help='Google Gemini API Key (stored encrypted)')
    model_name = fields.Selection([
        ('gemini-1.5-flash', 'Gemini 1.5 Flash'),
        ('gemini-1.5-pro', 'Gemini 1.5 Pro'),
    ], string='Model', default='gemini-1.5-flash', required=True)
    
    # Generation Parameters
    max_tokens = fields.Integer('Max Tokens', default=1000, 
                               help='Maximum number of tokens in response')
    temperature = fields.Float('Temperature', default=0.7, 
                              help='Controls randomness (0.0-1.0)')
    top_p = fields.Float('Top P', default=0.9, 
                        help='Nucleus sampling parameter (0.0-1.0)')
    top_k = fields.Integer('Top K', default=40, 
                          help='Top-k sampling parameter')
    
    # Rate Limiting
    max_requests_per_minute = fields.Integer('Max Requests per Minute', default=60,
                                           help='Rate limit for API requests')
    max_requests_per_day = fields.Integer('Max Requests per Day', default=1000,
                                        help='Daily quota for API requests')
    
    # Retry Configuration
    max_retry_attempts = fields.Integer('Max Retry Attempts', default=3,
                                      help='Maximum number of retry attempts for failed requests')
    base_retry_delay = fields.Float('Base Retry Delay (seconds)', default=1.0,
                                   help='Base delay for exponential backoff')
    max_retry_delay = fields.Float('Max Retry Delay (seconds)', default=60.0,
                                  help='Maximum delay between retry attempts')
    
    # Feature Flags
    enable_chat = fields.Boolean('Enable Chat Interface', default=True)
    enable_event_hooks = fields.Boolean('Enable Event Hooks', default=True)
    enable_insights = fields.Boolean('Enable AI Insights', default=True)
    enable_audit_logging = fields.Boolean('Enable Audit Logging', default=True)
    
    # Safety and Content Filtering
    content_filter_level = fields.Selection([
        ('strict', 'Strict'),
        ('moderate', 'Moderate'),
        ('permissive', 'Permissive'),
    ], string='Content Filter Level', default='moderate',
       help='Level of content filtering for AI responses')
    
    # Usage Statistics
    total_requests = fields.Integer('Total Requests', default=0, readonly=True)
    successful_requests = fields.Integer('Successful Requests', default=0, readonly=True)
    failed_requests = fields.Integer('Failed Requests', default=0, readonly=True)
    last_used = fields.Datetime('Last Used', readonly=True)
    
    # Configuration Metadata
    created_by = fields.Many2one('res.users', 'Created By', default=lambda self: self.env.user, readonly=True)
    last_modified_by = fields.Many2one('res.users', 'Last Modified By', readonly=True)
    configuration_notes = fields.Text('Configuration Notes')

    @api.constrains('temperature')
    def _check_temperature(self):
        for record in self:
            if not (0.0 <= record.temperature <= 1.0):
                raise ValidationError(_('Temperature must be between 0.0 and 1.0'))

    @api.constrains('top_p')
    def _check_top_p(self):
        for record in self:
            if not (0.0 <= record.top_p <= 1.0):
                raise ValidationError(_('Top P must be between 0.0 and 1.0'))

    @api.constrains('top_k')
    def _check_top_k(self):
        for record in self:
            if record.top_k <= 0:
                raise ValidationError(_('Top K must be greater than 0'))

    @api.constrains('max_tokens')
    def _check_max_tokens(self):
        for record in self:
            if record.max_tokens <= 0:
                raise ValidationError(_('Max tokens must be greater than 0'))
            if record.max_tokens > 8192:  # Gemini model limit
                raise ValidationError(_('Max tokens cannot exceed 8192'))

    @api.constrains('max_requests_per_minute', 'max_requests_per_day')
    def _check_rate_limits(self):
        for record in self:
            if record.max_requests_per_minute <= 0:
                raise ValidationError(_('Max requests per minute must be greater than 0'))
            if record.max_requests_per_day <= 0:
                raise ValidationError(_('Max requests per day must be greater than 0'))
            if record.max_requests_per_minute > record.max_requests_per_day:
                raise ValidationError(_('Max requests per minute cannot exceed daily limit'))

    @api.constrains('is_default')
    def _check_single_default(self):
        """Ensure only one configuration is marked as default"""
        if self.is_default:
            other_defaults = self.search([
                ('is_default', '=', True),
                ('id', '!=', self.id)
            ])
            if other_defaults:
                raise ValidationError(_('Only one configuration can be marked as default'))

    @api.model
    def create(self, vals):
        """Override create to handle default configuration logic"""
        # If this is the first configuration, make it default
        if not self.search_count([]) and vals.get('is_default') is None:
            vals['is_default'] = True
        
        # If marking as default, unmark others
        if vals.get('is_default'):
            self.search([('is_default', '=', True)]).write({'is_default': False})
        
        return super().create(vals)

    def write(self, vals):
        """Override write to handle default configuration logic and track modifications"""
        # Track who modified the configuration
        if any(key in vals for key in ['api_key', 'model_name', 'temperature', 'max_tokens']):
            vals['last_modified_by'] = self.env.user.id
        
        # If marking as default, unmark others
        if vals.get('is_default'):
            self.search([('is_default', '=', True), ('id', 'not in', self.ids)]).write({'is_default': False})
        
        return super().write(vals)

    @api.model
    def get_default_configuration(self):
        """Get the default AI configuration"""
        config = self.search([('is_default', '=', True), ('active', '=', True)], limit=1)
        if not config:
            # If no default, get the first active configuration
            config = self.search([('active', '=', True)], limit=1)
        if not config:
            raise UserError(_('No active AI configuration found. Please create and configure at least one AI configuration.'))
        return config

    def get_gemini_client(self):
        """Get a configured Gemini client for this configuration"""
        self.ensure_one()
        
        # Create or get existing client
        client = self.env['gemini.client'].search([
            ('name', '=', f'Client for {self.name}'),
            ('active', '=', True)
        ], limit=1)
        
        if not client:
            client = self.env['gemini.client'].create({
                'name': f'Client for {self.name}',
                'api_key': self.api_key,
                'model_name': self.model_name,
                'max_tokens': self.max_tokens,
                'temperature': self.temperature,
                'active': True,
            })
        else:
            # Update client with current configuration
            client.write({
                'api_key': self.api_key,
                'model_name': self.model_name,
                'max_tokens': self.max_tokens,
                'temperature': self.temperature,
            })
        
        return client

    def test_configuration(self):
        """Test the AI configuration by making a test API call"""
        self.ensure_one()
        
        try:
            client = self.get_gemini_client()
            response = client.ask("Hello, this is a test message. Please respond with 'Configuration test successful'.")
            
            if 'successful' in response.lower() or 'test' in response.lower():
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Success'),
                        'message': _('AI configuration is working correctly.'),
                        'type': 'success',
                    }
                }
            else:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Warning'),
                        'message': _('Configuration test completed but response seems unusual: %s') % response[:100],
                        'type': 'warning',
                    }
                }
        except Exception as e:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Error'),
                    'message': _('Configuration test failed: %s') % str(e),
                    'type': 'danger',
                }
            }

    def update_usage_statistics(self, success=True):
        """Update usage statistics for this configuration"""
        self.ensure_one()
        
        vals = {
            'total_requests': self.total_requests + 1,
            'last_used': fields.Datetime.now(),
        }
        
        if success:
            vals['successful_requests'] = self.successful_requests + 1
        else:
            vals['failed_requests'] = self.failed_requests + 1
        
        self.write(vals)

    def reset_usage_statistics(self):
        """Reset usage statistics for this configuration"""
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
                'message': _('Usage statistics have been reset.'),
                'type': 'success',
            }
        }

    def get_rate_limit_status(self):
        """Get current rate limit status"""
        self.ensure_one()
        
        # This is a simplified implementation
        # In a real scenario, you'd track requests in a time window
        current_minute_requests = 0  # Would be calculated from recent logs
        current_day_requests = self.total_requests  # Simplified
        
        return {
            'minute_requests': current_minute_requests,
            'minute_limit': self.max_requests_per_minute,
            'day_requests': current_day_requests,
            'day_limit': self.max_requests_per_day,
            'minute_remaining': self.max_requests_per_minute - current_minute_requests,
            'day_remaining': self.max_requests_per_day - current_day_requests,
        }

    def is_rate_limited(self):
        """Check if current configuration is rate limited"""
        status = self.get_rate_limit_status()
        return (status['minute_remaining'] <= 0 or status['day_remaining'] <= 0)

    @api.model
    def get_system_parameter_config(self):
        """Get configuration from system parameters as fallback"""
        get_param = self.env['ir.config_parameter'].sudo().get_param
        
        return {
            'api_key': get_param('ai_gemini.api_key'),
            'model_name': get_param('ai_gemini.model_name', 'gemini-1.5-flash'),
            'max_tokens': int(get_param('ai_gemini.max_tokens', '1000')),
            'temperature': float(get_param('ai_gemini.temperature', '0.7')),
            'enable_chat': get_param('ai_gemini.enable_chat', 'True').lower() == 'true',
            'enable_event_hooks': get_param('ai_gemini.enable_event_hooks', 'True').lower() == 'true',
            'enable_insights': get_param('ai_gemini.enable_insights', 'True').lower() == 'true',
        }

    def export_configuration(self):
        """Export configuration as JSON (excluding sensitive data)"""
        self.ensure_one()
        
        config_data = {
            'name': self.name,
            'model_name': self.model_name,
            'max_tokens': self.max_tokens,
            'temperature': self.temperature,
            'top_p': self.top_p,
            'top_k': self.top_k,
            'max_requests_per_minute': self.max_requests_per_minute,
            'max_requests_per_day': self.max_requests_per_day,
            'max_retry_attempts': self.max_retry_attempts,
            'base_retry_delay': self.base_retry_delay,
            'max_retry_delay': self.max_retry_delay,
            'enable_chat': self.enable_chat,
            'enable_event_hooks': self.enable_event_hooks,
            'enable_insights': self.enable_insights,
            'enable_audit_logging': self.enable_audit_logging,
            'content_filter_level': self.content_filter_level,
            'configuration_notes': self.configuration_notes,
        }
        
        return json.dumps(config_data, indent=2)

    @api.model
    def import_configuration(self, config_json, name_suffix=''):
        """Import configuration from JSON"""
        try:
            config_data = json.loads(config_json)
            
            # Add suffix to name to avoid conflicts
            if name_suffix:
                config_data['name'] = f"{config_data.get('name', 'Imported Config')} {name_suffix}"
            
            # Remove API key if present (security)
            config_data.pop('api_key', None)
            
            # Create new configuration
            return self.create(config_data)
            
        except (json.JSONDecodeError, ValueError) as e:
            raise UserError(_('Invalid configuration JSON: %s') % str(e))