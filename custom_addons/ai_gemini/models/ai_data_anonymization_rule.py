# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class AIDataAnonymizationRule(models.Model):
    _name = 'ai.data.anonymization.rule'
    _description = 'Data Anonymization Rules'
    _order = 'sequence, name'

    name = fields.Char('Rule Name', required=True)
    sequence = fields.Integer('Sequence', default=10)
    model_name = fields.Char('Model Name', required=True)
    field_name = fields.Char('Field Name', required=True)
    data_type = fields.Selection([
        ('name', 'Personal Name'),
        ('email', 'Email Address'),
        ('phone', 'Phone Number'),
        ('address', 'Address'),
        ('financial', 'Financial Data'),
        ('custom', 'Custom Pattern')
    ], required=True)
    anonymization_method = fields.Selection([
        ('mask', 'Mask Characters'),
        ('replace', 'Replace with Generic'),
        ('hash', 'Hash Value'),
        ('remove', 'Remove Completely')
    ], required=True)
    pattern = fields.Char('Regex Pattern')
    replacement = fields.Char('Replacement Value')
    active = fields.Boolean('Active', default=True)