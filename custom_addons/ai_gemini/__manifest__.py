# -*- coding: utf-8 -*-
{
    'name': 'AI Gemini Integration',
    'version': '17.0.1.0.0',
    'category': 'Productivity',
    'summary': 'Google Gemini AI integration for Odoo ERP with intelligent automation and insights',
    'description': """
AI Gemini Integration Module
============================

This module integrates Google Gemini AI with Odoo to provide:
- Intelligent automation for business processes
- AI-powered insights and analytics
- Natural language chat interface
- Event-driven AI responses
- Smart workflow automation

Key Features:
- Sales order analysis and summarization
- CRM lead insights and progression analysis
- Interactive AI chat interface
- Automated reporting and insights
- Configurable AI event hooks
- Comprehensive audit logging
- Data privacy and anonymization
- GDPR compliance features
    """,
    'author': 'Development Team',
    'website': 'https://github.com/your-repo/gemini-odoo-erp',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'web',
        'sale',
        'crm',
        'account',
        'stock',
        'project',
        'hr',
        'mail',
    ],
    'external_dependencies': {
        'python': [
            'google-generativeai',
            'requests',
        ],
    },
    'data': [
        'security/ir.model.access.csv',
        'security/security.xml',
        'data/ai_configuration_data.xml',
        'data/cron_jobs.xml',
        'views/ai_configuration_views.xml',
        'views/ai_event_log_views.xml',
        'views/ai_chat_session_views.xml',
        'views/ai_insight_views.xml',
        'views/ai_audit_log_views.xml',
        'views/ai_data_anonymization_rule_views.xml',
        'views/ai_compliance_settings_views.xml',
        'views/sale_order_views.xml',
        'views/crm_lead_views.xml',
        'views/menu_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'ai_gemini/static/src/js/chat_widget.js',
            'ai_gemini/static/src/css/chat_widget.css',
            'ai_gemini/static/src/xml/chat_widget.xml',
        ],
    },
    'demo': [
        'demo/demo_data.xml',
    ],
    'installable': True,
    'auto_install': False,
    'application': True,
    'sequence': 100,
    'pre_init_hook': 'pre_init_hook',
    'post_init_hook': 'post_init_hook',
    'uninstall_hook': 'uninstall_hook',
}