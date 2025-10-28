# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class AIComplianceSettings(models.Model):
    _name = 'ai.compliance.settings'
    _description = 'AI Compliance Configuration'
    _rec_name = 'name'

    name = fields.Char('Configuration Name', default='AI Compliance Settings', required=True)
    gdpr_enabled = fields.Boolean('GDPR Compliance Enabled', default=True)
    data_retention_days = fields.Integer('Data Retention Period (Days)', default=365)
    audit_level = fields.Selection([
        ('minimal', 'Minimal Logging'),
        ('standard', 'Standard Logging'),
        ('comprehensive', 'Comprehensive Logging')
    ], default='standard')
    auto_anonymize = fields.Boolean('Auto Anonymize Sensitive Data', default=True)
    consent_required = fields.Boolean('User Consent Required', default=True)
    ai_disabled_models = fields.Text('AI Disabled Models (JSON)')
    compliance_officer_email = fields.Char('Compliance Officer Email')
    last_audit_date = fields.Datetime('Last Compliance Audit')
    next_audit_date = fields.Datetime('Next Compliance Audit')
    
    @api.model
    def get_settings(self):
        """Get the current compliance settings"""
        settings = self.search([], limit=1)
        if not settings:
            settings = self.create({})
        return settings