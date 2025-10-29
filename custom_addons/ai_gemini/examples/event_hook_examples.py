# -*- coding: utf-8 -*-

"""
Event Hook Examples for AI Gemini Integration

This file contains example implementations of event hooks that demonstrate
how to use the event hook system for various business scenarios.

These examples serve as templates and can be customized for specific business needs.
"""

import logging
from odoo.addons.ai_gemini.event_hooks import event_hook, EventTypes, create_event_payload

_logger = logging.getLogger(__name__)


# Example 1: Simple event hook for sales order analysis
@event_hook(EventTypes.SALE_ORDER_CREATED, priority=10)
def analyze_new_sales_order(env, payload):
    """
    Analyze new sales orders and provide AI insights
    
    This hook is triggered when a new sales order is created and provides
    automated analysis of the order details, customer information, and potential risks.
    """
    try:
        # Get the sales order record
        order_id = payload.get('record_id')
        if not order_id:
            return {'status': 'error', 'message': 'No order ID in payload'}
        
        order = env['sale.order'].browse(order_id)
        if not order.exists():
            return {'status': 'error', 'message': 'Order not found'}
        
        # Prepare data for AI analysis
        order_data = {
            'customer_name': order.partner_id.name,
            'order_amount': order.amount_total,
            'currency': order.currency_id.name,
            'order_lines': len(order.order_line),
            'payment_terms': order.payment_term_id.name if order.payment_term_id else 'Standard',
            'salesperson': order.user_id.name if order.user_id else 'Unassigned',
        }
        
        # Create AI analysis prompt
        prompt = f"""
        Analyze this new sales order and provide insights:
        
        Customer: {order_data['customer_name']}
        Order Amount: {order_data['order_amount']} {order_data['currency']}
        Number of Items: {order_data['order_lines']}
        Payment Terms: {order_data['payment_terms']}
        Salesperson: {order_data['salesperson']}
        
        Please provide:
        1. Risk assessment (low/medium/high)
        2. Key observations about the order
        3. Recommended next actions
        4. Any potential concerns or opportunities
        
        Keep the analysis concise and actionable.
        """
        
        # Get AI analysis using Gemini client
        gemini_client = env['gemini.client'].get_default_client()
        analysis = gemini_client.ask_safe(
            prompt,
            context={'order_id': order_id, 'event': 'sale_order_analysis'},
            fallback_response="AI analysis temporarily unavailable. Please review order manually."
        )
        
        # Post the analysis as a message on the sales order
        order.message_post(
            body=f"<div class='alert alert-info'><h4>🤖 AI Order Analysis</h4><p>{analysis}</p></div>",
            message_type='comment',
            subtype_xmlid='mail.mt_note'
        )
        
        # Flag high-value orders for management attention
        if order.amount_total > 10000:  # Configurable threshold
            order.message_post(
                body="<div class='alert alert-warning'><h4>⚠️ High-Value Order Alert</h4><p>This order exceeds the high-value threshold and requires management review.</p></div>",
                message_type='comment',
                subtype_xmlid='mail.mt_note'
            )
        
        return {
            'status': 'success',
            'analysis': analysis,
            'order_amount': order.amount_total,
            'high_value_flag': order.amount_total > 10000
        }
        
    except Exception as e:
        _logger.error(f'Sales order analysis hook failed: {str(e)}')
        return {'status': 'error', 'message': str(e)}


# Example 2: CRM lead stage change analysis
@event_hook(EventTypes.CRM_LEAD_STAGE_CHANGED, priority=10)
def analyze_lead_progression(env, payload):
    """
    Analyze CRM lead stage changes and provide progression insights
    
    This hook provides AI-powered insights when leads move between stages,
    helping sales teams understand lead behavior and optimize their approach.
    """
    try:
        lead_id = payload.get('record_id')
        stage_data = payload.get('data', {})
        
        if not lead_id:
            return {'status': 'error', 'message': 'No lead ID in payload'}
        
        lead = env['crm.lead'].browse(lead_id)
        if not lead.exists():
            return {'status': 'error', 'message': 'Lead not found'}
        
        # Prepare lead data for analysis
        lead_data = {
            'lead_name': lead.name,
            'customer': lead.partner_name or 'Unknown',
            'current_stage': lead.stage_id.name if lead.stage_id else 'No Stage',
            'previous_stage': stage_data.get('previous_stage', 'Unknown'),
            'expected_revenue': lead.expected_revenue,
            'probability': lead.probability,
            'days_in_stage': (lead.write_date - lead.create_date).days if lead.write_date else 0,
            'source': lead.source_id.name if lead.source_id else 'Unknown',
        }
        
        # Create analysis prompt
        prompt = f"""
        Analyze this CRM lead stage progression:
        
        Lead: {lead_data['lead_name']}
        Customer: {lead_data['customer']}
        Stage Change: {lead_data['previous_stage']} → {lead_data['current_stage']}
        Expected Revenue: {lead_data['expected_revenue']}
        Probability: {lead_data['probability']}%
        Days in Previous Stage: {lead_data['days_in_stage']}
        Lead Source: {lead_data['source']}
        
        Please provide:
        1. Assessment of the stage progression (positive/concerning/neutral)
        2. Conversion probability analysis
        3. Recommended actions for the sales team
        4. Risk factors or opportunities identified
        5. Suggested timeline for next steps
        
        Keep the analysis practical and actionable.
        """
        
        # Get AI analysis
        gemini_client = env['gemini.client'].get_default_client()
        analysis = gemini_client.ask_safe(
            prompt,
            context={'lead_id': lead_id, 'event': 'lead_stage_analysis'},
            fallback_response="AI analysis temporarily unavailable. Please review lead progression manually."
        )
        
        # Post analysis to lead
        lead.message_post(
            body=f"<div class='alert alert-info'><h4>🎯 AI Lead Progression Analysis</h4><p>{analysis}</p></div>",
            message_type='comment',
            subtype_xmlid='mail.mt_note'
        )
        
        # Alert for leads stuck in stages too long
        if lead_data['days_in_stage'] > 30:  # Configurable threshold
            lead.message_post(
                body="<div class='alert alert-warning'><h4>⏰ Stale Lead Alert</h4><p>This lead has been in the previous stage for over 30 days. Consider follow-up actions.</p></div>",
                message_type='comment',
                subtype_xmlid='mail.mt_note'
            )
        
        return {
            'status': 'success',
            'analysis': analysis,
            'stage_change': f"{lead_data['previous_stage']} → {lead_data['current_stage']}",
            'stale_lead_flag': lead_data['days_in_stage'] > 30
        }
        
    except Exception as e:
        _logger.error(f'Lead progression analysis hook failed: {str(e)}')
        return {'status': 'error', 'message': str(e)}


# Example 3: Invoice overdue notification with AI analysis
@event_hook(EventTypes.ACCOUNT_INVOICE_OVERDUE, priority=15)
def analyze_overdue_invoice(env, payload):
    """
    Analyze overdue invoices and provide collection insights
    
    This hook provides AI-powered analysis for overdue invoices,
    helping the finance team prioritize collection efforts.
    """
    try:
        invoice_id = payload.get('record_id')
        if not invoice_id:
            return {'status': 'error', 'message': 'No invoice ID in payload'}
        
        invoice = env['account.move'].browse(invoice_id)
        if not invoice.exists():
            return {'status': 'error', 'message': 'Invoice not found'}
        
        # Calculate overdue information
        from datetime import date
        days_overdue = (date.today() - invoice.invoice_date_due).days if invoice.invoice_date_due else 0
        
        # Prepare invoice data
        invoice_data = {
            'invoice_number': invoice.name,
            'customer': invoice.partner_id.name,
            'amount': invoice.amount_total,
            'currency': invoice.currency_id.name,
            'days_overdue': days_overdue,
            'payment_terms': invoice.invoice_payment_term_id.name if invoice.invoice_payment_term_id else 'Standard',
            'customer_credit_limit': invoice.partner_id.credit_limit,
            'customer_total_due': invoice.partner_id.credit,
        }
        
        # Create analysis prompt
        prompt = f"""
        Analyze this overdue invoice for collection strategy:
        
        Invoice: {invoice_data['invoice_number']}
        Customer: {invoice_data['customer']}
        Amount: {invoice_data['amount']} {invoice_data['currency']}
        Days Overdue: {invoice_data['days_overdue']}
        Payment Terms: {invoice_data['payment_terms']}
        Customer Credit Limit: {invoice_data['customer_credit_limit']}
        Customer Total Outstanding: {invoice_data['customer_total_due']}
        
        Please provide:
        1. Collection priority (high/medium/low)
        2. Recommended collection approach
        3. Risk assessment for this customer
        4. Suggested communication strategy
        5. Timeline for escalation if needed
        
        Focus on practical collection strategies.
        """
        
        # Get AI analysis
        gemini_client = env['gemini.client'].get_default_client()
        analysis = gemini_client.ask_safe(
            prompt,
            context={'invoice_id': invoice_id, 'event': 'overdue_invoice_analysis'},
            fallback_response="AI analysis temporarily unavailable. Please review overdue invoice manually."
        )
        
        # Post analysis to invoice
        invoice.message_post(
            body=f"<div class='alert alert-warning'><h4>💰 AI Collection Analysis</h4><p>{analysis}</p></div>",
            message_type='comment',
            subtype_xmlid='mail.mt_note'
        )
        
        # Create activity for follow-up if severely overdue
        if days_overdue > 60:  # Configurable threshold
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_call').id,
                'summary': f'Urgent: Follow up on severely overdue invoice {invoice.name}',
                'note': f'Invoice is {days_overdue} days overdue. AI recommends immediate action.',
                'res_id': invoice.id,
                'res_model_id': env.ref('account.model_account_move').id,
                'user_id': invoice.invoice_user_id.id if invoice.invoice_user_id else env.user.id,
            })
        
        return {
            'status': 'success',
            'analysis': analysis,
            'days_overdue': days_overdue,
            'urgent_flag': days_overdue > 60,
            'amount': invoice.amount_total
        }
        
    except Exception as e:
        _logger.error(f'Overdue invoice analysis hook failed: {str(e)}')
        return {'status': 'error', 'message': str(e)}


# Example 4: Project task completion analysis
@event_hook(EventTypes.PROJECT_TASK_COMPLETED, priority=10)
def analyze_task_completion(env, payload):
    """
    Analyze completed project tasks for insights and improvements
    
    This hook provides analysis of completed tasks to identify patterns,
    performance insights, and improvement opportunities.
    """
    try:
        task_id = payload.get('record_id')
        if not task_id:
            return {'status': 'error', 'message': 'No task ID in payload'}
        
        task = env['project.task'].browse(task_id)
        if not task.exists():
            return {'status': 'error', 'message': 'Task not found'}
        
        # Calculate task metrics
        planned_hours = task.planned_hours or 0
        effective_hours = sum(task.timesheet_ids.mapped('unit_amount'))
        variance = effective_hours - planned_hours if planned_hours > 0 else 0
        
        # Prepare task data
        task_data = {
            'task_name': task.name,
            'project': task.project_id.name if task.project_id else 'No Project',
            'assignee': task.user_ids[0].name if task.user_ids else 'Unassigned',
            'planned_hours': planned_hours,
            'actual_hours': effective_hours,
            'variance_hours': variance,
            'variance_percentage': (variance / planned_hours * 100) if planned_hours > 0 else 0,
            'completion_date': task.date_end,
            'priority': task.priority,
        }
        
        # Create analysis prompt
        prompt = f"""
        Analyze this completed project task:
        
        Task: {task_data['task_name']}
        Project: {task_data['project']}
        Assignee: {task_data['assignee']}
        Planned Hours: {task_data['planned_hours']}
        Actual Hours: {task_data['actual_hours']}
        Variance: {task_data['variance_hours']} hours ({task_data['variance_percentage']:.1f}%)
        Priority: {task_data['priority']}
        
        Please provide:
        1. Performance assessment (on-time/delayed, over/under budget)
        2. Insights about time estimation accuracy
        3. Lessons learned for future similar tasks
        4. Recommendations for process improvement
        5. Recognition points for good performance
        
        Focus on actionable insights for project management.
        """
        
        # Get AI analysis
        gemini_client = env['gemini.client'].get_default_client()
        analysis = gemini_client.ask_safe(
            prompt,
            context={'task_id': task_id, 'event': 'task_completion_analysis'},
            fallback_response="AI analysis temporarily unavailable. Task completion recorded."
        )
        
        # Post analysis to task
        task.message_post(
            body=f"<div class='alert alert-success'><h4>✅ AI Task Completion Analysis</h4><p>{analysis}</p></div>",
            message_type='comment',
            subtype_xmlid='mail.mt_note'
        )
        
        # Flag significant variances for review
        if abs(task_data['variance_percentage']) > 25:  # Configurable threshold
            task.message_post(
                body=f"<div class='alert alert-info'><h4>📊 Estimation Variance Alert</h4><p>This task had a {task_data['variance_percentage']:.1f}% variance from planned hours. Consider reviewing estimation methods.</p></div>",
                message_type='comment',
                subtype_xmlid='mail.mt_note'
            )
        
        return {
            'status': 'success',
            'analysis': analysis,
            'variance_percentage': task_data['variance_percentage'],
            'significant_variance': abs(task_data['variance_percentage']) > 25
        }
        
    except Exception as e:
        _logger.error(f'Task completion analysis hook failed: {str(e)}')
        return {'status': 'error', 'message': str(e)}


# Utility function to trigger events manually (for testing)
def trigger_test_event(env, event_name, model_name, record_id, additional_data=None):
    """
    Utility function to manually trigger events for testing purposes
    
    Args:
        env: Odoo environment
        event_name: Name of the event to trigger
        model_name: Odoo model name
        record_id: Record ID
        additional_data: Additional data to include in payload
    """
    payload = create_event_payload(
        model_name=model_name,
        record_id=record_id,
        data=additional_data or {},
        user_id=env.user.id
    )
    
    hook_manager = env['event.hook.manager'].search([('active', '=', True)], limit=1)
    if hook_manager:
        return hook_manager.trigger_event(event_name, payload)
    else:
        _logger.warning('No active event hook manager found')
        return {'status': 'error', 'message': 'No active event hook manager'}