# AI Gemini Integration Module

## Overview

This module integrates Google Gemini AI with Odoo Community Edition 17 to provide intelligent automation, natural language processing, and smart business insights across all ERP modules.

## Features

- **Intelligent Automation**: AI-powered business process automation
- **Smart Insights**: Automated analysis and reporting
- **Chat Interface**: Natural language interaction with business data
- **Event Hooks**: Configurable AI responses to business events
- **Security & Compliance**: GDPR-compliant data handling and audit trails
- **Performance Monitoring**: Comprehensive logging and monitoring

## Installation

### Prerequisites

1. **Python Dependencies**: Install required Python packages:
   ```bash
   pip install google-generativeai requests
   ```

2. **Google Gemini API Key**: Obtain an API key from Google AI Studio:
   - Visit https://makersuite.google.com/app/apikey
   - Create a new API key
   - Keep the key secure for configuration

### Installation Steps

1. **Copy Module**: Place the `ai_gemini` folder in your Odoo custom addons directory

2. **Update Apps List**: In Odoo, go to Apps > Update Apps List

3. **Install Module**: Search for "AI Gemini Integration" and click Install

4. **Configure API Key**: 
   - Go to Settings > AI Gemini > Configuration
   - Create a new configuration with your Gemini API key
   - Set the configuration as active

### Post-Installation Configuration

1. **Security Groups**: Assign users to appropriate AI Gemini security groups:
   - AI Gemini User: Basic access to chat and insights
   - AI Gemini Manager: Configuration and management access
   - AI Gemini Administrator: Full access including audit logs

2. **Event Hooks**: Configure which business events should trigger AI analysis:
   - Sales order creation and confirmation
   - CRM lead stage changes
   - Invoice overdue notifications
   - Custom business events

3. **Data Privacy**: Review and configure data anonymization rules:
   - Personal information (names, emails, phones)
   - Financial data (amounts, account numbers)
   - Custom sensitive data patterns

## Module Structure

```
ai_gemini/
├── __init__.py                 # Module initialization
├── __manifest__.py            # Module manifest and dependencies
├── hooks.py                   # Installation hooks
├── README.md                  # This file
├── controllers/               # Web controllers
│   ├── __init__.py
│   ├── chat_controller.py     # Chat interface API
│   └── api_controller.py      # General API endpoints
├── models/                    # Data models
│   ├── __init__.py
│   ├── ai_configuration.py    # AI configuration model
│   ├── ai_event_log.py       # Event logging model
│   ├── ai_chat_session.py    # Chat session model
│   ├── ai_insight.py         # AI insights model
│   ├── ai_audit_log.py       # Audit logging model
│   ├── ai_data_anonymization_rule.py  # Anonymization rules
│   ├── ai_compliance_settings.py      # Compliance settings
│   ├── gemini_client.py      # Gemini API client
│   └── event_hook_manager.py # Event hook system
├── views/                     # XML views and menus
├── static/                    # Frontend assets
│   └── src/
│       ├── js/               # JavaScript components
│       ├── css/              # Stylesheets
│       └── xml/              # QWeb templates
├── security/                  # Security configuration
│   ├── ir.model.access.csv   # Access control
│   └── security.xml          # Security groups and rules
├── data/                      # Default data
│   └── ai_configuration_data.xml  # Default configuration
└── demo/                      # Demo data
    └── demo_data.xml         # Sample data for testing
```

## Configuration

### AI Configuration

The module supports multiple AI configurations for different use cases:

- **Model Selection**: Choose between Gemini-1.5-flash (faster) or Gemini-1.5-pro (more capable)
- **Token Limits**: Configure maximum tokens per request
- **Temperature**: Control response creativity (0.0 = deterministic, 1.0 = creative)
- **Timeout Settings**: API request timeout configuration

### Event Hooks

Configure which business events trigger AI analysis:

- **Sales Events**: Order creation, confirmation, cancellation
- **CRM Events**: Lead creation, stage changes, conversion
- **Inventory Events**: Stock movements, reorder points
- **Financial Events**: Invoice creation, payment, overdue

### Data Privacy

Configure data anonymization and privacy settings:

- **Automatic Anonymization**: Enable/disable automatic PII detection
- **Custom Rules**: Define custom anonymization patterns
- **GDPR Compliance**: Enable GDPR-compliant data handling
- **Audit Logging**: Configure audit trail detail level

## Usage

### Chat Interface

Access the AI chat interface from any Odoo page:
1. Look for the AI chat widget (usually in the bottom right)
2. Click to open the chat interface
3. Type natural language questions about your business data
4. Receive contextual AI responses

### Automated Insights

AI insights are automatically generated based on business events:
- View insights in the AI Insights menu
- Insights are categorized by type (sales, CRM, inventory, etc.)
- Priority levels help focus on important insights
- Insights can be marked as viewed or archived

### Event Monitoring

Monitor AI event processing:
- View event logs in the AI Event Log menu
- Track processing times and success rates
- Monitor API usage and costs
- Review error logs for troubleshooting

## Upgrade Procedures

### Minor Updates (Bug Fixes)

1. **Backup**: Always backup your database before upgrading
2. **Update Files**: Replace module files with new version
3. **Upgrade Module**: In Odoo Apps, click "Upgrade" on the AI Gemini module
4. **Test**: Verify functionality after upgrade

### Major Updates (New Features)

1. **Review Changes**: Check release notes for breaking changes
2. **Backup**: Create full database backup
3. **Test Environment**: Test upgrade in development environment first
4. **Update Dependencies**: Update Python dependencies if required
5. **Upgrade Module**: Perform module upgrade in production
6. **Reconfigure**: Review and update configuration as needed

## Troubleshooting

### Common Issues

1. **API Key Errors**:
   - Verify API key is correct and active
   - Check API key permissions in Google AI Studio
   - Ensure HTTPS connectivity to Google APIs

2. **Performance Issues**:
   - Review API rate limits and usage
   - Check database query performance
   - Monitor system resource usage

3. **Data Privacy Concerns**:
   - Review anonymization rules
   - Check audit logs for data access
   - Verify GDPR compliance settings

### Support

For technical support and bug reports:
- Check the module documentation
- Review system logs for error details
- Contact your system administrator
- Submit issues to the project repository

## License

This module is licensed under LGPL-3. See the LICENSE file for details.

## Contributing

Contributions are welcome! Please follow the project contribution guidelines and submit pull requests for review.