# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class AIInsight(models.Model):
    _name = 'ai.insight'
    _description = 'AI Generated Insights'
    _order = 'priority desc, create_date desc'

    title = fields.Char('Insight Title', required=True)
    content = fields.Html('Insight Content')
    insight_type = fields.Selection([
        ('sales', 'Sales Analysis'),
        ('crm', 'CRM Insights'),
        ('inventory', 'Inventory Forecast'),
        ('financial', 'Financial Analysis')
    ], required=True, index=True)
    priority = fields.Selection([
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical')
    ], default='medium', required=True, index=True)
    related_record = fields.Reference(
        selection='_get_related_models',
        string='Related Record'
    )
    expiry_date = fields.Datetime('Expiry Date')
    viewed = fields.Boolean('Viewed', default=False)
    user_id = fields.Many2one('res.users', 'Generated For', default=lambda self: self.env.user)

    @api.model
    def _get_related_models(self):
        """Get available models for reference field"""
        return [
            ('sale.order', 'Sales Order'),
            ('crm.lead', 'CRM Lead'),
            ('account.move', 'Invoice'),
            ('stock.picking', 'Stock Picking'),
            ('project.project', 'Project'),
        ]