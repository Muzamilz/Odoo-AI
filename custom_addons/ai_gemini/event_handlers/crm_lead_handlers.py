# -*- coding: utf-8 -*-

"""
CRM Lead Event Handlers

This module contains event hook handlers for CRM lead events.
These handlers provide AI-powered analysis and automation for lead management.
"""

import logging
from odoo.addons.ai_gemini.event_hooks import event_hook, EventTypes

_logger = logging.getLogger(__name__)


@event_hook(EventTypes.CRM_LEAD_CREATED, priority=10)
def analyze_new_crm_lead(env, payload):
    """
    Analyze new CRM leads and provide initial insights
    
    This handler provides AI analysis of new leads including:
    - Initial qualification assessment
    - Lead scoring and prioritization
    - Recommended first actions
    - Risk and opportunity identification
    
    Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
    """
    try:
        lead_id = payload.get('record_id')
        if not lead_id:
            return {'status': 'error', 'message': 'No lead ID in payload'}
        
        lead = env['crm.lead'].browse(lead_id)
        if not lead.exists():
            return {'status': 'error', 'message': 'Lead not found'}
        
        # Skip if AI analysis already done
        if lead.ai_analysis_done:
            _logger.debug(f'AI analysis already completed for lead {lead.name}')
            return {'status': 'skipped', 'message': 'Analysis already completed'}
        
        # Get lead data from payload
        lead_data = payload.get('data', {})
        
        # Get Gemini client
        gemini_client = env['gemini.client'].get_default_client()
        
        # Create lead qualification prompt
        prompt = _create_lead_qualification_prompt(lead_data)
        
        # Get AI analysis with context
        analysis = gemini_client.ask(
            prompt,
            context={
                'lead_id': lead_id,
                'partner_id': lead.partner_id.id if lead.partner_id else None,
                'event': 'lead_created_analysis',
                'expected_revenue': lead_data.get('sales', {}).get('expected_revenue', 0)
            }
        )
        
        # Process and store analysis results
        analysis_result = _process_lead_qualification(env, lead, analysis, lead_data)
        
        # Post analysis message to lead
        _post_lead_analysis_message(lead, analysis, analysis_result)
        
        # Handle high-priority leads
        if analysis_result.get('priority_level') == 'high':
            _handle_high_priority_lead(env, lead, analysis_result)
        
        # Handle low-quality leads
        if analysis_result.get('qualification_score', 50) < 30:
            _handle_low_quality_lead(env, lead, analysis_result)
        
        # Log successful analysis
        _logger.info(f'AI lead qualification completed for {lead.name}: Score={analysis_result.get("qualification_score")}, Priority={analysis_result.get("priority_level")}')
        
        return {
            'status': 'success',
            'analysis': analysis,
            'qualification_score': analysis_result.get('qualification_score'),
            'priority_level': analysis_result.get('priority_level'),
            'expected_revenue': lead_data.get('sales', {}).get('expected_revenue', 0)
        }
        
    except Exception as e:
        _logger.error(f'CRM lead analysis failed for lead {lead_id}: {str(e)}')
        return {'status': 'error', 'message': str(e)}


@event_hook(EventTypes.CRM_LEAD_STAGE_CHANGED, priority=10)
def analyze_lead_stage_progression(env, payload):
    """
    Analyze CRM lead stage changes and provide progression insights
    
    This handler analyzes lead stage changes to provide insights about:
    - Stage progression appropriateness
    - Conversion probability updates
    - Risk factors for the new stage
    - Recommended actions for stage success
    
    Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
    """
    try:
        lead_id = payload.get('record_id')
        if not lead_id:
            return {'status': 'error', 'message': 'No lead ID in payload'}
        
        lead = env['crm.lead'].browse(lead_id)
        if not lead.exists():
            return {'status': 'error', 'message': 'Lead not found'}
        
        # Get lead data from payload
        lead_data = payload.get('data', {})
        stage_change = lead_data.get('stage_change', {})
        
        # Get Gemini client
        gemini_client = env['gemini.client'].get_default_client()
        
        # Create stage progression analysis prompt
        prompt = _create_stage_progression_prompt(lead_data, stage_change)
        
        # Get AI analysis
        analysis = gemini_client.ask(
            prompt,
            context={
                'lead_id': lead_id,
                'event': 'lead_stage_progression_analysis',
                'stage_change': stage_change
            }
        )
        
        # Process stage progression results
        progression_result = _process_stage_progression(env, lead, analysis, lead_data, stage_change)
        
        # Post stage progression analysis to lead
        _post_stage_progression_message(lead, analysis, progression_result, stage_change)
        
        # Handle stagnant leads
        if progression_result.get('stagnant_flag'):
            _handle_stagnant_lead(env, lead, progression_result)
        
        # Handle rapid progression
        if progression_result.get('rapid_progression_flag'):
            _handle_rapid_progression(env, lead, progression_result)
        
        # Create follow-up activities
        _create_stage_followup_activities(env, lead, analysis, progression_result)
        
        _logger.info(f'Lead stage progression analysis completed for {lead.name}: {stage_change.get("previous_stage")} → {stage_change.get("new_stage")}')
        
        return {
            'status': 'success',
            'analysis': analysis,
            'stage_change': f"{stage_change.get('previous_stage')} → {stage_change.get('new_stage')}",
            'progression_score': progression_result.get('progression_score'),
            'stagnant_flag': progression_result.get('stagnant_flag')
        }
        
    except Exception as e:
        _logger.error(f'Lead stage progression analysis failed for lead {lead_id}: {str(e)}')
        return {'status': 'error', 'message': str(e)}


def _create_lead_qualification_prompt(lead_data):
    """Create qualification prompt for new leads"""
    lead_info = lead_data.get('lead', {})
    partner_info = lead_data.get('partner', {})
    sales_info = lead_data.get('sales', {})
    source_info = lead_data.get('source', {})
    
    prompt = f"""
    Analyze this new CRM lead for qualification and prioritization:

    LEAD DETAILS:
    - Lead: {lead_info.get('name', 'Unknown')}
    - Description: {lead_info.get('description', 'No description')[:300]}
    - Contact: {lead_info.get('email_from', 'No email')} | {lead_info.get('phone', 'No phone')}

    PROSPECT INFORMATION:
    - Company/Contact: {partner_info.get('name', 'Unknown')}
    - Type: {'Company' if partner_info.get('is_company') else 'Individual'}
    - Location: {partner_info.get('city', '')}, {partner_info.get('country', 'Unknown')}
    - Industry: {partner_info.get('industry', 'Not specified')}

    SALES POTENTIAL:
    - Expected Revenue: {sales_info.get('expected_revenue', 0)}
    - Current Probability: {sales_info.get('probability', 0)}%
    - Priority: {sales_info.get('priority', 'Normal')}

    LEAD SOURCE:
    - Source: {source_info.get('source', 'Unknown')}
    - Campaign: {source_info.get('campaign', 'No campaign')}
    - Medium: {source_info.get('medium', 'No medium')}

    QUALIFICATION ANALYSIS REQUIRED:

    1. LEAD QUALIFICATION SCORE (0-100):
       - Assess lead quality based on available information
       - Consider contact completeness, company profile, revenue potential
       - Factor in lead source quality and campaign effectiveness

    2. PRIORITY LEVEL (High/Medium/Low):
       - Determine urgency for follow-up
       - Consider revenue potential and conversion likelihood
       - Account for competitive factors and timing

    3. INITIAL ASSESSMENT:
       - Lead completeness and data quality
       - Fit with ideal customer profile
       - Potential deal size and timeline

    4. RISK FACTORS:
       - Missing critical information
       - Low engagement indicators
       - Competitive or market risks

    5. RECOMMENDED FIRST ACTIONS:
       - Immediate next steps for qualification
       - Information gathering priorities
       - Engagement strategy recommendations
       - Timeline for initial contact

    Focus on actionable qualification criteria and specific next steps for the sales team.
    """
    
    return prompt


def _create_stage_progression_prompt(lead_data, stage_change):
    """Create stage progression analysis prompt"""
    lead_info = lead_data.get('lead', {})
    sales_info = lead_data.get('sales', {})
    stage_info = lead_data.get('stage', {})
    activities_info = lead_data.get('activities', {})
    communication_info = lead_data.get('communication', {})
    
    prompt = f"""
    Analyze this CRM lead stage progression for optimization insights:

    LEAD PROGRESSION:
    - Lead: {lead_info.get('name', 'Unknown')}
    - Stage Change: {stage_change.get('previous_stage', 'Unknown')} → {stage_change.get('new_stage', 'Unknown')}
    - Days in Previous Stage: {stage_info.get('days_in_stage', 0)}
    - Change Date: {stage_change.get('change_date', 'Now')}

    CURRENT METRICS:
    - Expected Revenue: {sales_info.get('expected_revenue', 0)}
    - Probability: {sales_info.get('probability', 0)}%
    - Priority: {sales_info.get('priority', 'Normal')}

    ENGAGEMENT HISTORY:
    - Total Activities: {activities_info.get('total_activities', 0)}
    - Overdue Activities: {activities_info.get('overdue_activities', 0)}
    - Communication Messages: {communication_info.get('total_messages', 0)}
    - Inbound/Outbound Ratio: {communication_info.get('inbound_messages', 0)}/{communication_info.get('outbound_messages', 0)}

    STAGE PROGRESSION ANALYSIS REQUIRED:

    1. PROGRESSION ASSESSMENT:
       - Is this stage change appropriate and timely?
       - Was the lead ready for this progression?
       - Are there missing qualification steps?

    2. CONVERSION PROBABILITY UPDATE:
       - Should the probability be adjusted for the new stage?
       - What factors support or challenge the current probability?
       - Realistic timeline to close from this stage?

    3. STAGE-SPECIFIC RISKS:
       - What could prevent success in this new stage?
       - Competitive or timing risks to address
       - Internal process or resource constraints

    4. SUCCESS FACTORS:
       - What needs to happen to advance to the next stage?
       - Key stakeholders to engage
       - Information or resources required

    5. RECOMMENDED ACTIONS:
       - Immediate next steps for this stage
       - Timeline for stage activities
       - Escalation or support needs
       - Communication strategy adjustments

    Provide specific, actionable guidance for maximizing success in the new stage.
    """
    
    return prompt


def _process_lead_qualification(env, lead, analysis, lead_data):
    """Process lead qualification analysis and extract insights"""
    try:
        analysis_lower = analysis.lower()
        
        # Extract qualification score
        qualification_score = 50  # Default
        import re
        score_matches = re.findall(r'(?:score|qualification)[:\s]*(\d+)', analysis_lower)
        if score_matches:
            try:
                qualification_score = float(score_matches[0])
            except ValueError:
                pass
        
        # Determine priority level
        priority_level = 'medium'  # Default
        if 'high priority' in analysis_lower or 'urgent' in analysis_lower:
            priority_level = 'high'
        elif 'low priority' in analysis_lower or 'low quality' in analysis_lower:
            priority_level = 'low'
        
        # Update lead probability if suggested
        new_probability = lead.probability
        prob_matches = re.findall(r'probability[:\s]*(\d+)%?', analysis_lower)
        if prob_matches:
            try:
                suggested_prob = float(prob_matches[0])
                if 0 <= suggested_prob <= 100:
                    new_probability = suggested_prob
            except ValueError:
                pass
        
        # Update lead fields
        lead.write({
            'ai_analysis_done': True,
            'ai_conversion_probability': new_probability,
            'probability': new_probability,  # Update actual probability if AI suggests change
        })
        
        # Create AI insight record
        env['ai.insight'].create({
            'name': f'Lead Qualification: {lead.name}',
            'insight_type': 'lead_qualification',
            'res_model': 'crm.lead',
            'res_id': lead.id,
            'insight_data': analysis,
            'confidence_score': 75.0,
            'status': 'active',
        })
        
        return {
            'qualification_score': qualification_score,
            'priority_level': priority_level,
            'new_probability': new_probability
        }
        
    except Exception as e:
        _logger.error(f'Failed to process lead qualification for {lead.name}: {str(e)}')
        return {'qualification_score': 50, 'priority_level': 'medium', 'new_probability': lead.probability}


def _process_stage_progression(env, lead, analysis, lead_data, stage_change):
    """Process stage progression analysis"""
    try:
        analysis_lower = analysis.lower()
        
        # Calculate progression score
        progression_score = 70.0  # Default
        
        if 'appropriate' in analysis_lower or 'ready' in analysis_lower:
            progression_score += 15
        elif 'premature' in analysis_lower or 'not ready' in analysis_lower:
            progression_score -= 20
        
        if 'stagnant' in analysis_lower or 'stuck' in analysis_lower:
            progression_score -= 25
        elif 'progressing well' in analysis_lower:
            progression_score += 10
        
        progression_score = max(0, min(100, progression_score))
        
        # Check for stagnation flags
        days_in_previous_stage = lead_data.get('stage', {}).get('days_in_stage', 0)
        stagnant_flag = days_in_previous_stage > 30 or 'stagnant' in analysis_lower
        
        # Check for rapid progression
        rapid_progression_flag = days_in_previous_stage < 3 and 'rapid' in analysis_lower
        
        # Update lead with progression analysis
        lead.write({
            'stage_progression_score': progression_score,
            'ai_stage_analysis': analysis[:1000] + '...' if len(analysis) > 1000 else analysis,
        })
        
        return {
            'progression_score': progression_score,
            'stagnant_flag': stagnant_flag,
            'rapid_progression_flag': rapid_progression_flag
        }
        
    except Exception as e:
        _logger.error(f'Failed to process stage progression for {lead.name}: {str(e)}')
        return {'progression_score': 50, 'stagnant_flag': False, 'rapid_progression_flag': False}


def _post_lead_analysis_message(lead, analysis, analysis_result):
    """Post lead qualification analysis message"""
    qualification_score = analysis_result.get('qualification_score', 50)
    priority_level = analysis_result.get('priority_level', 'medium')
    
    # Choose alert class based on qualification score
    if qualification_score >= 70:
        alert_class = 'alert-success'
    elif qualification_score >= 40:
        alert_class = 'alert-warning'
    else:
        alert_class = 'alert-danger'
    
    # Add priority badge
    priority_badge = f'<span class="badge badge-{"danger" if priority_level == "high" else "warning" if priority_level == "medium" else "secondary"}">{priority_level.title()} Priority</span>'
    
    message_body = f"""
    <div class='{alert_class}'>
        <h4>🎯 AI Lead Qualification {priority_badge}</h4>
        <p><strong>Qualification Score:</strong> {qualification_score}/100</p>
        <div style='margin-top: 10px;'>
            {analysis}
        </div>
    </div>
    """
    
    lead.message_post(
        body=message_body,
        message_type='comment',
        subtype_xmlid='mail.mt_note'
    )


def _post_stage_progression_message(lead, analysis, progression_result, stage_change):
    """Post stage progression analysis message"""
    progression_score = progression_result.get('progression_score', 50)
    
    # Choose alert class based on progression score
    if progression_score >= 70:
        alert_class = 'alert-success'
    elif progression_score >= 40:
        alert_class = 'alert-info'
    else:
        alert_class = 'alert-warning'
    
    # Add progression badges
    badges = []
    if progression_result.get('stagnant_flag'):
        badges.append('<span class="badge badge-warning">Stagnant</span>')
    if progression_result.get('rapid_progression_flag'):
        badges.append('<span class="badge badge-info">Rapid Progress</span>')
    
    badges_html = ' '.join(badges)
    
    message_body = f"""
    <div class='{alert_class}'>
        <h4>📈 AI Stage Progression Analysis {badges_html}</h4>
        <p><strong>Stage Change:</strong> {stage_change.get('previous_stage')} → {stage_change.get('new_stage')}</p>
        <p><strong>Progression Score:</strong> {progression_score}/100</p>
        <div style='margin-top: 10px;'>
            {analysis}
        </div>
    </div>
    """
    
    lead.message_post(
        body=message_body,
        message_type='comment',
        subtype_xmlid='mail.mt_note'
    )


def _handle_high_priority_lead(env, lead, analysis_result):
    """Handle high-priority leads with special attention"""
    try:
        # Create urgent activity for salesperson
        assignee = lead.user_id if lead.user_id else env.user
        
        env['mail.activity'].create({
            'activity_type_id': env.ref('mail.mail_activity_data_call').id,
            'summary': f'High-priority lead requires immediate attention: {lead.name}',
            'note': f'AI analysis flagged this lead as HIGH PRIORITY.\n\nLead: {lead.name}\nExpected Revenue: {lead.expected_revenue}\nQualification Score: {analysis_result.get("qualification_score", "N/A")}\n\nImmediate follow-up required.',
            'res_id': lead.id,
            'res_model_id': env.ref('crm.model_crm_lead').id,
            'user_id': assignee.id,
            'date_deadline': env.context.get('today', lead.create_date.date()),
        })
        
        _logger.info(f'High-priority lead processing completed for {lead.name}')
        
    except Exception as e:
        _logger.error(f'Failed to handle high-priority lead {lead.name}: {str(e)}')


def _handle_low_quality_lead(env, lead, analysis_result):
    """Handle low-quality leads with appropriate actions"""
    try:
        # Post low-quality warning
        lead.message_post(
            body=f"""
            <div class='alert alert-warning'>
                <h4>⚠️ Low-Quality Lead Alert</h4>
                <p>This lead has a low qualification score and may require additional qualification or nurturing.</p>
                <p><strong>Qualification Score:</strong> {analysis_result.get('qualification_score', 'N/A')}/100</p>
            </div>
            """,
            message_type='comment',
            subtype_xmlid='mail.mt_note'
        )
        
        # Create qualification activity
        if lead.user_id:
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_todo').id,
                'summary': f'Additional qualification needed for lead: {lead.name}',
                'note': f'AI analysis indicates this lead needs additional qualification.\n\nConsider:\n- Gathering more contact information\n- Validating budget and timeline\n- Confirming decision-making authority',
                'res_id': lead.id,
                'res_model_id': env.ref('crm.model_crm_lead').id,
                'user_id': lead.user_id.id,
            })
        
    except Exception as e:
        _logger.error(f'Failed to handle low-quality lead {lead.name}: {str(e)}')


def _handle_stagnant_lead(env, lead, progression_result):
    """Handle leads that have been stagnant in stages"""
    try:
        # Create stagnation alert activity
        assignee = lead.user_id if lead.user_id else env.user
        
        env['mail.activity'].create({
            'activity_type_id': env.ref('mail.mail_activity_data_call').id,
            'summary': f'Stagnant lead requires action: {lead.name}',
            'note': f'This lead has been stagnant and needs immediate attention.\n\nLead: {lead.name}\nCurrent Stage: {lead.stage_id.name if lead.stage_id else "No Stage"}\nDays in Stage: {lead.days_in_current_stage}\n\nConsider re-qualification or nurturing strategy.',
            'res_id': lead.id,
            'res_model_id': env.ref('crm.model_crm_lead').id,
            'user_id': assignee.id,
        })
        
        _logger.warning(f'Stagnant lead flagged: {lead.name} - {lead.days_in_current_stage} days in current stage')
        
    except Exception as e:
        _logger.error(f'Failed to handle stagnant lead {lead.name}: {str(e)}')


def _handle_rapid_progression(env, lead, progression_result):
    """Handle leads with rapid stage progression"""
    try:
        # Create rapid progression review activity
        if lead.user_id:
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_todo').id,
                'summary': f'Review rapid progression for lead: {lead.name}',
                'note': f'This lead has progressed rapidly through stages.\n\nLead: {lead.name}\nCurrent Stage: {lead.stage_id.name if lead.stage_id else "No Stage"}\n\nPlease verify all qualification criteria have been met.',
                'res_id': lead.id,
                'res_model_id': env.ref('crm.model_crm_lead').id,
                'user_id': lead.user_id.id,
            })
        
    except Exception as e:
        _logger.error(f'Failed to handle rapid progression for lead {lead.name}: {str(e)}')


def _create_stage_followup_activities(env, lead, analysis, progression_result):
    """Create follow-up activities based on stage progression analysis"""
    try:
        analysis_lower = analysis.lower()
        
        # Check for specific action recommendations
        if 'call' in analysis_lower or 'phone' in analysis_lower:
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_call').id,
                'summary': f'Follow-up call for {lead.name}',
                'note': f'AI recommends a follow-up call based on stage progression.\n\nLead: {lead.name}\nStage: {lead.stage_id.name if lead.stage_id else "No Stage"}',
                'res_id': lead.id,
                'res_model_id': env.ref('crm.model_crm_lead').id,
                'user_id': lead.user_id.id if lead.user_id else env.user.id,
            })
        
        # Check for meeting recommendations
        if 'meeting' in analysis_lower or 'demo' in analysis_lower:
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_meeting').id,
                'summary': f'Schedule meeting/demo for {lead.name}',
                'note': f'AI recommends scheduling a meeting or demo.\n\nLead: {lead.name}\nStage: {lead.stage_id.name if lead.stage_id else "No Stage"}',
                'res_id': lead.id,
                'res_model_id': env.ref('crm.model_crm_lead').id,
                'user_id': lead.user_id.id if lead.user_id else env.user.id,
            })
        
    except Exception as e:
        _logger.error(f'Failed to create stage follow-up activities for {lead.name}: {str(e)}')