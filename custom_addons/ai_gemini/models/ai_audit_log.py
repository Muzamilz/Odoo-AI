# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class AIAuditLog(models.Model):
    _name = 'ai.audit.log'
    _description = 'AI Operations Audit Log'
    _order = 'timestamp desc'

    operation_type = fields.Selection([
        ('api_call', 'API Call'),
        ('decision', 'AI Decision'),
        ('data_access', 'Data Access'),
        ('configuration', 'Configuration Change')
    ], required=True, index=True)
    user_id = fields.Many2one('res.users', 'User', required=True, default=lambda self: self.env.user)
    model_name = fields.Char('Model Name')
    record_id = fields.Integer('Record ID')
    input_data = fields.Text('Input Data (Anonymized)')
    output_data = fields.Text('Output Data')
    data_classification = fields.Selection([
        ('public', 'Public'),
        ('internal', 'Internal'),
        ('confidential', 'Confidential'),
        ('restricted', 'Restricted')
    ], default='internal', index=True)
    anonymized = fields.Boolean('Data Anonymized', default=False)
    compliance_flags = fields.Text('Compliance Flags')
    timestamp = fields.Datetime('Timestamp', default=fields.Datetime.now, required=True)
    ip_address = fields.Char('IP Address')
    user_agent = fields.Char('User Agent')