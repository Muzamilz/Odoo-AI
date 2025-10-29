# -*- coding: utf-8 -*-

import logging
import json
from odoo import models, fields, api, _
from odoo.exceptions import UserError
from ..event_hooks import create_event_payload, EventTypes

_logger = logging.getLogger(__name__)


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    # Add fields to track AI analysis
    ai_analysis_done = fields.Boolean('AI Analysis Done', default=False, readonly=True)
    ai_conversion_probability = fields.Float('AI Conversion Probability', readonly=True, help='AI-predicted conversion probability (%)')
    ai_risk_factors = fields.Text('AI Risk Factors', readonly=True)
    ai_opportunities = fields.Text('AI Opportunities', readonly=True)
    ai_next_actions = fields.Text('AI Recommended Actions', readonly=True)
    ai_stage_analysis = fields.Text('AI Stage Analysis', readonly=True)
    days_in_current_stage = fields.Integer('Days in Current Stage', compute='_compute_days_in_stage', store=True)
    stage_progression_score = fields.Float('Stage Progression Score', readonly=True, help='AI-calculated progression score')

    @api.depends('stage_id', 'write_date', 'create_date')
    def _compute_days_in_stage(self):
        """Compute days spent in current stage"""
        for lead in self:
            if lead.stage_id:
                # Use write_date as approximation for stage change date
                stage_date = lead.write_date or lead.create_date
                if stage_date:
                    days = (fields.Datetime.now() - stage_date).days
                    lead.days_in_current_stage = max(0, days)
                else:
                    lead.days_in_current_stage = 0
            else:
                lead.days_in_current_stage = 0

    def write(self, vals):
        """Override write to detect stage changes and trigger events"""
        # Track stage changes for each lead
        stage_changes = {}
        
        if 'stage_id' in vals:
            for lead in self:
                old_stage = lead.stage_id
                new_stage_id = vals['stage_id']
                new_stage = self.env['crm.stage'].browse(new_stage_id) if new_stage_id else False
                
                if old_stage != new_stage:
                    stage_changes[lead.id] = {
                        'lead': lead,
                        'old_stage': old_stage,
                        'new_stage': new_stage,
                    }
        
        # Perform the write operation
        result = super().write(vals)
        
        # Trigger stage change events
        for lead_id, change_data in stage_changes.items():
            self._trigger_stage_change_event(change_data)
        
        return result

    @api.model
    def create(self, vals):
        """Override create to trigger lead creation event"""
        # Create the lead first
        lead = super().create(vals)
        
        # Trigger lead creation event
        self._trigger_lead_created_event(lead)
        
        return lead

    def _trigger_lead_created_event(self, lead):
        """Trigger the CRM lead created event"""
        try:
            # Prepare lead data for AI analysis
            lead_data = self._prepare_lead_data_for_ai(lead)
            
            # Create event payload
            payload = create_event_payload(
                model_name='crm.lead',
                record_id=lead.id,
                data=lead_data,
                user_id=self.env.user.id,
                event_type='created'
            )
            
            # Trigger the event
            hook_manager = self.env['event.hook.manager'].search([('active', '=', True)], limit=1)
            if hook_manager:
                result = hook_manager.trigger_event(EventTypes.CRM_LEAD_CREATED, payload)
                _logger.info(f'CRM lead created event triggered for lead {lead.name}: {result.get("status")}')
            else:
                _logger.warning('No active event hook manager found for CRM lead creation')
                
        except Exception as e:
            _logger.error(f'Failed to trigger CRM lead created event for {lead.name}: {str(e)}')

    def _trigger_stage_change_event(self, change_data):
        """Trigger the CRM lead stage change event"""
        try:
            lead = change_data['lead']
            old_stage = change_data['old_stage']
            new_stage = change_data['new_stage']
            
            # Prepare lead data with stage change information
            lead_data = self._prepare_lead_data_for_ai(lead)
            lead_data.update({
                'stage_change': {
                    'previous_stage': old_stage.name if old_stage else 'No Stage',
                    'previous_stage_id': old_stage.id if old_stage else None,
                    'new_stage': new_stage.name if new_stage else 'No Stage',
                    'new_stage_id': new_stage.id if new_stage else None,
                    'change_date': fields.Datetime.now(),
                }
            })
            
            # Create event payload
            payload = create_event_payload(
                model_name='crm.lead',
                record_id=lead.id,
                data=lead_data,
                user_id=self.env.user.id,
                event_type='stage_changed'
            )
            
            # Trigger the event
            hook_manager = self.env['event.hook.manager'].search([('active', '=', True)], limit=1)
            if hook_manager:
                result = hook_manager.trigger_event(EventTypes.CRM_LEAD_STAGE_CHANGED, payload)
                _logger.info(f'CRM lead stage change event triggered for lead {lead.name}: {result.get("status")}')
                
        except Exception as e:
            _logger.error(f'Failed to trigger CRM lead stage change event for {lead.name}: {str(e)}')

    def _prepare_lead_data_for_ai(self, lead):
        """Prepare comprehensive lead data for AI analysis"""
        # Lead basic information
        lead_info = {
            'name': lead.name,
            'description': lead.description or '',
            'email_from': lead.email_from,
            'phone': lead.phone,
            'mobile': lead.mobile,
            'website': lead.website,
            'create_date': lead.create_date,
            'write_date': lead.write_date,
        }
        
        # Customer/Partner information
        partner_info = {}
        if lead.partner_id:
            partner = lead.partner_id
            partner_info = {
                'name': partner.name,
                'is_company': partner.is_company,
                'country': partner.country_id.name if partner.country_id else None,
                'state': partner.state_id.name if partner.state_id else None,
                'city': partner.city,
                'industry': partner.industry_id.name if partner.industry_id else None,
                'credit_limit': partner.credit_limit,
                'total_receivable': partner.credit,
            }
        elif lead.partner_name:
            partner_info = {
                'name': lead.partner_name,
                'country': lead.country_id.name if lead.country_id else None,
                'state': lead.state_id.name if lead.state_id else None,
                'city': lead.city,
            }
        
        # Sales information
        sales_info = {
            'expected_revenue': lead.expected_revenue,
            'probability': lead.probability,
            'priority': lead.priority,
            'user_id': lead.user_id.name if lead.user_id else None,
            'team_id': lead.team_id.name if lead.team_id else None,
        }
        
        # Stage and pipeline information
        stage_info = {
            'current_stage': lead.stage_id.name if lead.stage_id else 'No Stage',
            'stage_id': lead.stage_id.id if lead.stage_id else None,
            'days_in_stage': lead.days_in_current_stage,
        }
        
        # Source and campaign information
        source_info = {
            'source': lead.source_id.name if lead.source_id else None,
            'campaign': lead.campaign_id.name if lead.campaign_id else None,
            'medium': lead.medium_id.name if lead.medium_id else None,
            'referred': lead.referred,
        }
        
        # Activity and engagement information
        activities = lead.activity_ids
        activity_info = {
            'total_activities': len(activities),
            'overdue_activities': len(activities.filtered(lambda a: a.date_deadline < fields.Date.today())),
            'last_activity_date': max(activities.mapped('date_deadline')) if activities else None,
        }
        
        # Communication history
        messages = lead.message_ids.filtered(lambda m: m.message_type in ['email', 'comment'])
        communication_info = {
            'total_messages': len(messages),
            'last_message_date': max(messages.mapped('date')) if messages else None,
            'inbound_messages': len(messages.filtered(lambda m: m.author_id != lead.user_id.partner_id)),
            'outbound_messages': len(messages.filtered(lambda m: m.author_id == lead.user_id.partner_id)),
        }
        
        return {
            'lead': lead_info,
            'partner': partner_info,
            'sales': sales_info,
            'stage': stage_info,
            'source': source_info,
            'activities': activity_info,
            'communication': communication_info,
        }

    def action_trigger_ai_analysis(self):
        """Manual action to trigger AI analysis for lead"""
        self.ensure_one()
        
        try:
            # Prepare lead data
            lead_data = self._prepare_lead_data_for_ai(self)
            
            # Get Gemini client
            gemini_client = self.env['gemini.client'].get_default_client()
            
            # Create comprehensive analysis prompt
            prompt = self._create_lead_analysis_prompt(lead_data)
            
            # Get AI analysis
            analysis = gemini_client.ask(
                prompt,
                context={
                    'lead_id': self.id,
                    'partner_id': self.partner_id.id if self.partner_id else None,
                    'event': 'manual_lead_analysis'
                }
            )
            
            # Process and store analysis results
            self._process_lead_analysis_result(analysis)
            
            # Post analysis to lead
            self.message_post(
                body=f"""
                <div class='alert alert-info'>
                    <h4>🎯 AI Lead Analysis (Manual)</h4>
                    <p>{analysis}</p>
                </div>
                """,
                message_type='comment',
                subtype_xmlid='mail.mt_note'
            )
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('AI Analysis Complete'),
                    'message': _('AI analysis has been completed and posted to the lead.'),
                    'type': 'success',
                }
            }
            
        except Exception as e:
            _logger.error(f'Manual AI analysis failed for lead {self.name}: {str(e)}')
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Analysis Failed'),
                    'message': _('AI analysis failed: %s') % str(e),
                    'type': 'danger',
                }
            }

    def _create_lead_analysis_prompt(self, lead_data):
        """Create comprehensive analysis prompt for lead"""
        lead_info = lead_data.get('lead', {})
        partner_info = lead_data.get('partner', {})
        sales_info = lead_data.get('sales', {})
        stage_info = lead_data.get('stage', {})
        source_info = lead_data.get('source', {})
        activities_info = lead_data.get('activities', {})
        communication_info = lead_data.get('communication', {})
        
        prompt = f"""
        Analyze this CRM lead and provide comprehensive insights for sales optimization:

        LEAD INFORMATION:
        - Lead: {lead_info.get('name', 'Unknown')}
        - Description: {lead_info.get('description', 'No description')[:200]}
        - Contact: {lead_info.get('email_from', 'No email')} | {lead_info.get('phone', 'No phone')}
        - Created: {lead_info.get('create_date', 'Unknown')}

        PROSPECT DETAILS:
        - Company/Contact: {partner_info.get('name', 'Unknown')}
        - Type: {'Company' if partner_info.get('is_company') else 'Individual'}
        - Location: {partner_info.get('city', '')}, {partner_info.get('state', '')}, {partner_info.get('country', 'Unknown')}
        - Industry: {partner_info.get('industry', 'Not specified')}

        SALES METRICS:
        - Expected Revenue: {sales_info.get('expected_revenue', 0)}
        - Current Probability: {sales_info.get('probability', 0)}%
        - Priority: {sales_info.get('priority', 'Normal')}
        - Assigned to: {sales_info.get('user_id', 'Unassigned')}
        - Sales Team: {sales_info.get('team_id', 'No team')}

        PIPELINE STATUS:
        - Current Stage: {stage_info.get('current_stage', 'No stage')}
        - Days in Stage: {stage_info.get('days_in_stage', 0)}

        LEAD SOURCE:
        - Source: {source_info.get('source', 'Unknown')}
        - Campaign: {source_info.get('campaign', 'No campaign')}
        - Medium: {source_info.get('medium', 'No medium')}

        ENGAGEMENT METRICS:
        - Total Activities: {activities_info.get('total_activities', 0)}
        - Overdue Activities: {activities_info.get('overdue_activities', 0)}
        - Total Messages: {communication_info.get('total_messages', 0)}
        - Inbound/Outbound: {communication_info.get('inbound_messages', 0)}/{communication_info.get('outbound_messages', 0)}

        ANALYSIS REQUIRED:

        1. CONVERSION PROBABILITY ASSESSMENT:
           - Provide a realistic conversion probability (0-100%)
           - Justify the assessment based on available data
           - Compare with current probability setting

        2. RISK FACTORS IDENTIFICATION:
           - List potential risks that could prevent conversion
           - Assess engagement level and responsiveness
           - Identify timeline or competitive risks

        3. OPPORTUNITY IDENTIFICATION:
           - Highlight positive indicators and strengths
           - Identify upselling or cross-selling opportunities
           - Note relationship building opportunities

        4. RECOMMENDED NEXT ACTIONS:
           - Specific, actionable next steps
           - Timeline recommendations
           - Communication strategy suggestions
           - Resource allocation advice

        5. STAGE PROGRESSION ANALYSIS:
           - Is the lead progressing appropriately?
           - Should the stage be advanced or reconsidered?
           - What's needed to move to the next stage?

        Provide practical, actionable insights focused on maximizing conversion probability and sales efficiency.
        Be specific about timelines, actions, and success metrics where applicable.
        """
        
        return prompt

    def _process_lead_analysis_result(self, analysis):
        """Process AI analysis result and extract structured insights"""
        try:
            analysis_lower = analysis.lower()
            
            # Extract conversion probability
            conversion_probability = self.probability  # Default to current
            
            # Look for probability mentions in the analysis
            import re
            prob_matches = re.findall(r'(\d+)%?\s*(?:probability|chance|likelihood)', analysis_lower)
            if prob_matches:
                try:
                    conversion_probability = float(prob_matches[0])
                except ValueError:
                    pass
            
            # Extract risk factors (look for risk-related sections)
            risk_factors = ''
            risk_section = re.search(r'risk factors?[:\s]*(.*?)(?:\n\n|\d+\.)', analysis, re.IGNORECASE | re.DOTALL)
            if risk_section:
                risk_factors = risk_section.group(1).strip()[:500]
            
            # Extract opportunities
            opportunities = ''
            opp_section = re.search(r'opportunit(?:y|ies)[:\s]*(.*?)(?:\n\n|\d+\.)', analysis, re.IGNORECASE | re.DOTALL)
            if opp_section:
                opportunities = opp_section.group(1).strip()[:500]
            
            # Extract next actions
            next_actions = ''
            action_section = re.search(r'(?:next actions?|recommendations?)[:\s]*(.*?)(?:\n\n|\d+\.)', analysis, re.IGNORECASE | re.DOTALL)
            if action_section:
                next_actions = action_section.group(1).strip()[:500]
            
            # Calculate stage progression score based on days in stage and analysis
            stage_score = 100.0  # Default
            if self.days_in_current_stage > 30:
                stage_score -= min(30, self.days_in_current_stage - 30)  # Reduce score for stale leads
            
            if 'stagnant' in analysis_lower or 'stuck' in analysis_lower:
                stage_score -= 20
            elif 'progressing' in analysis_lower or 'advancing' in analysis_lower:
                stage_score += 10
            
            stage_score = max(0, min(100, stage_score))
            
            # Update lead with analysis results
            self.write({
                'ai_analysis_done': True,
                'ai_conversion_probability': conversion_probability,
                'ai_risk_factors': risk_factors,
                'ai_opportunities': opportunities,
                'ai_next_actions': next_actions,
                'ai_stage_analysis': analysis[:1000] + '...' if len(analysis) > 1000 else analysis,
                'stage_progression_score': stage_score,
            })
            
            # Create AI insight record
            self.env['ai.insight'].create({
                'name': f'Lead Analysis: {self.name}',
                'insight_type': 'lead_analysis',
                'res_model': 'crm.lead',
                'res_id': self.id,
                'insight_data': analysis,
                'confidence_score': 80.0,  # Default confidence
                'status': 'active',
            })
            
            # Create activities for high-priority actions
            if 'urgent' in analysis_lower or 'immediate' in analysis_lower:
                self.env['mail.activity'].create({
                    'activity_type_id': self.env.ref('mail.mail_activity_data_call').id,
                    'summary': f'Urgent follow-up required for lead: {self.name}',
                    'note': f'AI analysis indicates urgent action needed.\n\nRecommended actions: {next_actions[:200]}',
                    'res_id': self.id,
                    'res_model_id': self.env.ref('crm.model_crm_lead').id,
                    'user_id': self.user_id.id if self.user_id else self.env.user.id,
                    'date_deadline': fields.Date.today(),
                })
            
        except Exception as e:
            _logger.error(f'Failed to process lead analysis result for {self.name}: {str(e)}')

    def action_view_ai_insights(self):
        """Action to view AI insights for this lead"""
        self.ensure_one()
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('AI Insights for %s') % self.name,
            'res_model': 'ai.insight',
            'view_mode': 'tree,form',
            'domain': [
                ('res_model', '=', 'crm.lead'),
                ('res_id', '=', self.id)
            ],
            'context': {
                'default_res_model': 'crm.lead',
                'default_res_id': self.id,
            }
        }