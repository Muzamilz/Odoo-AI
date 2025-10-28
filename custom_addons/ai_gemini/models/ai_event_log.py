# -*- coding: utf-8 -*-

import logging
from odoo import models, fields, api, _

_logger = logging.getLogger(__name__)


class AIEventLog(models.Model):
    _name = 'ai.event.log'
    _description = 'AI Event Processing Log'
    _order = 'create_date desc'
    _rec_name = 'event_name'

    event_name = fields.Char('Event Name', required=True, index=True)
    event_data = fields.Text('Event Data')
    ai_response = fields.Text('AI Response')
    processing_time = fields.Float('Processing Time (seconds)')
    status = fields.Selection([
        ('success', 'Success'),
        ('error', 'Error'),
        ('timeout', 'Timeout')
    ], required=True, index=True)
    error_message = fields.Text('Error Message')
    model_name = fields.Char('Model Name', help='Gemini model used for this request')
    user_id = fields.Many2one('res.users', 'User', default=lambda self: self.env.user)
    
    @api.model
    def cleanup_old_logs(self, days=90):
        """Clean up logs older than specified days"""
        cutoff_date = fields.Datetime.subtract(fields.Datetime.now(), days=days)
        old_logs = self.search([('create_date', '<', cutoff_date)])
        count = len(old_logs)
        old_logs.unlink()
        _logger.info(f'Cleaned up {count} old AI event logs')
        return count