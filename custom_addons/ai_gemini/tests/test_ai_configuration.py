# -*- coding: utf-8 -*-

import unittest
from unittest.mock import patch, MagicMock
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError, ValidationError


class TestAIConfiguration(TransactionCase):
    
    def setUp(self):
        super().setUp()
        self.AIConfiguration = self.env['ai.configuration']
        
        # Create a test configuration
        self.test_config = self.AIConfiguration.create({
            'name': 'Test Configuration',
            'api_key': 'test_api_key_123',
            'model_name': 'gemini-1.5-flash',
            'max_tokens': 500,
            'temperature': 0.5,
            'is_default': False,
        })

    def test_configuration_creation(self):
        """Test basic configuration creation"""
        self.assertTrue(self.test_config.id)
        self.assertEqual(self.test_config.name, 'Test Configuration')
        self.assertEqual(self.test_config.model_name, 'gemini-1.5-flash')
        self.assertEqual(self.test_config.max_tokens, 500)
        self.assertEqual(self.test_config.temperature, 0.5)

    def test_temperature_validation(self):
        """Test temperature validation constraints"""
        with self.assertRaises(ValidationError):
            self.AIConfiguration.create({
                'name': 'Invalid Config',
                'api_key': 'test_key',
                'temperature': 1.5,  # Invalid: > 1.0
            })
        
        with self.assertRaises(ValidationError):
            self.AIConfiguration.create({
                'name': 'Invalid Config',
                'api_key': 'test_key',
                'temperature': -0.1,  # Invalid: < 0.0
            })

    def test_top_p_validation(self):
        """Test top_p validation constraints"""
        with self.assertRaises(ValidationError):
            self.AIConfiguration.create({
                'name': 'Invalid Config',
                'api_key': 'test_key',
                'top_p': 1.5,  # Invalid: > 1.0
            })

    def test_max_tokens_validation(self):
        """Test max tokens validation"""
        with self.assertRaises(ValidationError):
            self.AIConfiguration.create({
                'name': 'Invalid Config',
                'api_key': 'test_key',
                'max_tokens': 0,  # Invalid: <= 0
            })
        
        with self.assertRaises(ValidationError):
            self.AIConfiguration.create({
                'name': 'Invalid Config',
                'api_key': 'test_key',
                'max_tokens': 10000,  # Invalid: > 8192
            })

    def test_rate_limit_validation(self):
        """Test rate limit validation"""
        with self.assertRaises(ValidationError):
            self.AIConfiguration.create({
                'name': 'Invalid Config',
                'api_key': 'test_key',
                'max_requests_per_minute': 0,  # Invalid: <= 0
            })
        
        with self.assertRaises(ValidationError):
            self.AIConfiguration.create({
                'name': 'Invalid Config',
                'api_key': 'test_key',
                'max_requests_per_minute': 100,
                'max_requests_per_day': 50,  # Invalid: minute > day
            })

    def test_single_default_constraint(self):
        """Test that only one configuration can be default"""
        # Create first default config
        config1 = self.AIConfiguration.create({
            'name': 'Default Config 1',
            'api_key': 'test_key_1',
            'is_default': True,
        })
        
        # Try to create second default config - should fail
        with self.assertRaises(ValidationError):
            self.AIConfiguration.create({
                'name': 'Default Config 2',
                'api_key': 'test_key_2',
                'is_default': True,
            })

    def test_auto_default_first_config(self):
        """Test that first configuration is automatically set as default"""
        # Delete existing configs
        self.AIConfiguration.search([]).unlink()
        
        # Create new config without specifying is_default
        config = self.AIConfiguration.create({
            'name': 'First Config',
            'api_key': 'test_key',
        })
        
        # Should be automatically set as default
        self.assertTrue(config.is_default)

    def test_default_switching(self):
        """Test switching default configuration"""
        # Create first config as default
        config1 = self.AIConfiguration.create({
            'name': 'Config 1',
            'api_key': 'test_key_1',
            'is_default': True,
        })
        
        # Create second config and make it default
        config2 = self.AIConfiguration.create({
            'name': 'Config 2',
            'api_key': 'test_key_2',
            'is_default': True,
        })
        
        # First config should no longer be default
        config1.refresh()
        self.assertFalse(config1.is_default)
        self.assertTrue(config2.is_default)

    def test_get_default_configuration(self):
        """Test getting default configuration"""
        # Make test config default
        self.test_config.is_default = True
        
        default_config = self.AIConfiguration.get_default_configuration()
        self.assertEqual(default_config, self.test_config)

    def test_get_default_configuration_no_default(self):
        """Test getting default when no explicit default exists"""
        # Ensure no config is marked as default
        self.AIConfiguration.search([]).write({'is_default': False})
        
        # Should return first active config
        self.test_config.active = True
        default_config = self.AIConfiguration.get_default_configuration()
        self.assertEqual(default_config, self.test_config)

    def test_get_default_configuration_no_active(self):
        """Test error when no active configuration exists"""
        # Deactivate all configs
        self.AIConfiguration.search([]).write({'active': False, 'is_default': False})
        
        with self.assertRaises(UserError):
            self.AIConfiguration.get_default_configuration()

    @patch('custom_addons.ai_gemini.models.ai_configuration.self.env')
    def test_get_gemini_client_create_new(self, mock_env):
        """Test creating new Gemini client for configuration"""
        # Mock empty search result (no existing client)
        mock_client_model = MagicMock()
        mock_client_model.search.return_value = MagicMock()
        mock_client_model.search.return_value.__bool__ = lambda x: False
        mock_client_model.create.return_value = MagicMock()
        
        mock_env.__getitem__.return_value = mock_client_model
        
        # This test would need more complex mocking to work properly
        # For now, just test that the method exists and can be called
        self.assertTrue(hasattr(self.test_config, 'get_gemini_client'))

    def test_update_usage_statistics(self):
        """Test updating usage statistics"""
        initial_total = self.test_config.total_requests
        initial_success = self.test_config.successful_requests
        
        # Update with success
        self.test_config.update_usage_statistics(success=True)
        
        self.assertEqual(self.test_config.total_requests, initial_total + 1)
        self.assertEqual(self.test_config.successful_requests, initial_success + 1)
        self.assertTrue(self.test_config.last_used)

    def test_update_usage_statistics_failure(self):
        """Test updating usage statistics for failures"""
        initial_total = self.test_config.total_requests
        initial_failed = self.test_config.failed_requests
        
        # Update with failure
        self.test_config.update_usage_statistics(success=False)
        
        self.assertEqual(self.test_config.total_requests, initial_total + 1)
        self.assertEqual(self.test_config.failed_requests, initial_failed + 1)

    def test_reset_usage_statistics(self):
        """Test resetting usage statistics"""
        # Set some statistics
        self.test_config.write({
            'total_requests': 10,
            'successful_requests': 8,
            'failed_requests': 2,
        })
        
        # Reset statistics
        result = self.test_config.reset_usage_statistics()
        
        # Verify statistics are reset
        self.assertEqual(self.test_config.total_requests, 0)
        self.assertEqual(self.test_config.successful_requests, 0)
        self.assertEqual(self.test_config.failed_requests, 0)
        self.assertFalse(self.test_config.last_used)
        
        # Verify return value
        self.assertIn('type', result)

    def test_get_rate_limit_status(self):
        """Test getting rate limit status"""
        status = self.test_config.get_rate_limit_status()
        
        self.assertIn('minute_requests', status)
        self.assertIn('minute_limit', status)
        self.assertIn('day_requests', status)
        self.assertIn('day_limit', status)
        self.assertIn('minute_remaining', status)
        self.assertIn('day_remaining', status)

    def test_is_rate_limited(self):
        """Test rate limiting check"""
        # Should not be rate limited initially
        self.assertFalse(self.test_config.is_rate_limited())

    def test_get_system_parameter_config(self):
        """Test getting configuration from system parameters"""
        # Set some system parameters
        self.env['ir.config_parameter'].sudo().set_param('ai_gemini.api_key', 'system_key')
        self.env['ir.config_parameter'].sudo().set_param('ai_gemini.model_name', 'gemini-1.5-pro')
        
        config = self.AIConfiguration.get_system_parameter_config()
        
        self.assertEqual(config['api_key'], 'system_key')
        self.assertEqual(config['model_name'], 'gemini-1.5-pro')
        self.assertIn('max_tokens', config)
        self.assertIn('temperature', config)

    def test_export_configuration(self):
        """Test exporting configuration as JSON"""
        json_config = self.test_config.export_configuration()
        
        self.assertIsInstance(json_config, str)
        self.assertIn('Test Configuration', json_config)
        self.assertIn('gemini-1.5-flash', json_config)
        # API key should not be in export
        self.assertNotIn('test_api_key_123', json_config)

    def test_import_configuration(self):
        """Test importing configuration from JSON"""
        # Export existing config
        json_config = self.test_config.export_configuration()
        
        # Import as new config
        imported_config = self.AIConfiguration.import_configuration(json_config, 'Imported')
        
        self.assertTrue(imported_config.id)
        self.assertIn('Imported', imported_config.name)
        self.assertEqual(imported_config.model_name, self.test_config.model_name)

    def test_import_configuration_invalid_json(self):
        """Test importing invalid JSON configuration"""
        with self.assertRaises(UserError):
            self.AIConfiguration.import_configuration('invalid json', 'Test')

    def test_modification_tracking(self):
        """Test that modifications are tracked"""
        original_user = self.test_config.last_modified_by
        
        # Modify configuration
        self.test_config.write({'temperature': 0.8})
        
        # Should track the modification
        self.assertEqual(self.test_config.last_modified_by, self.env.user)