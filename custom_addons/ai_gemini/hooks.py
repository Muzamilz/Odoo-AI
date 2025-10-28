# -*- coding: utf-8 -*-

import logging
from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)


def pre_init_hook(cr):
    """
    Pre-initialization hook for ai_gemini module.
    This function is called before the module is installed.
    """
    _logger.info("AI Gemini module pre-initialization started")
    
    # Check if required Python dependencies are available
    try:
        import google.generativeai as genai
        _logger.info("Google Generative AI library found")
    except ImportError:
        _logger.warning("Google Generative AI library not found. Please install: pip install google-generativeai")
    
    try:
        import requests
        _logger.info("Requests library found")
    except ImportError:
        _logger.warning("Requests library not found. Please install: pip install requests")


def post_init_hook(cr, registry):
    """
    Post-initialization hook for ai_gemini module.
    This function is called after the module is installed.
    """
    _logger.info("AI Gemini module post-initialization started")
    
    env = api.Environment(cr, SUPERUSER_ID, {})
    
    # Create default AI configuration if it doesn't exist
    ai_config = env['ai.configuration'].search([('name', '=', 'Default Gemini Configuration')])
    if not ai_config:
        _logger.info("Creating default AI configuration")
        env['ai.configuration'].create({
            'name': 'Default Gemini Configuration',
            'model_name': 'gemini-1.5-flash',
            'max_tokens': 1000,
            'temperature': 0.7,
            'active': False,  # Requires manual API key setup
        })
    
    # Create default compliance settings
    compliance_settings = env['ai.compliance.settings'].search([])
    if not compliance_settings:
        _logger.info("Creating default compliance settings")
        env['ai.compliance.settings'].create({
            'gdpr_enabled': True,
            'data_retention_days': 365,
            'audit_level': 'standard',
            'auto_anonymize': True,
            'consent_required': True,
        })
    
    _logger.info("AI Gemini module post-initialization completed")


def uninstall_hook(cr, registry):
    """
    Uninstall hook for ai_gemini module.
    This function is called when the module is uninstalled.
    """
    _logger.info("AI Gemini module uninstall started")
    
    env = api.Environment(cr, SUPERUSER_ID, {})
    
    # Clean up any temporary data or configurations
    # Note: Main data is preserved for audit purposes
    
    _logger.info("AI Gemini module uninstall completed")