# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class AIChatSession(models.Model):
    _name = 'ai.chat.session'
    _description = 'AI Chat Session'
    _order = 'last_activity desc'

    user_id = fields.Many2one('res.users', 'User', required=True, default=lambda self: self.env.user)
    session_id = fields.Char('Session ID', required=True, index=True)
    context_data = fields.Text('Context Data')
    message_count = fields.Integer('Message Count', default=0)
    last_activity = fields.Datetime('Last Activity', default=fields.Datetime.now)
    active = fields.Boolean('Active', default=True)
    
    @api.model
    def cleanup_inactive_sessions(self, hours=24):
        """Clean up inactive sessions older than specified hours"""
        cutoff_date = fields.Datetime.subtract(fields.Datetime.now(), hours=hours)
        inactive_sessions = self.search([
            ('last_activity', '<', cutoff_date),
            ('active', '=', True)
        ])
        inactive_sessions.write({'active': False})
        return len(inactive_sessions)