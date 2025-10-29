# -*- coding: utf-8 -*-

"""
Sales Order Event Handlers

This module contains event hook handlers for sales order events.
These handlers provide AI-powered analysis and automation for sales processes.
"""

import logging
from odoo.addons.ai_gemini.event_hooks import event_hook, EventTypes

_logger = logging.getLogger(__name__)


@event_hook(EventTypes.SALE_ORDER_CREATED, priority=10)
def analyze_new_sales_order(env, payload):
    """
    Analyze new sales orders and provide AI insights
    
    This handler provides comprehensive AI analysis of new sales orders including:
    - Risk assessment based on customer and order data
    - Order value analysis and recommendations
    - Customer relationship insights
    - Automatic flagging of high-value or high-risk orders
    
    Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
    """
    try:
        order_id = payload.get('record_id')
        if not order_id:
            return {'status': 'error', 'message': 'No order ID in payload'}
        
        order = env['sale.order'].browse(order_id)
        if not order.exists():
            return {'status': 'error', 'message': 'Order not found'}
        
        # Skip if AI analysis already done
        if order.ai_analysis_done:
            _logger.debug(f'AI analysis already completed for order {order.name}')
            return {'status': 'skipped', 'message': 'Analysis already completed'}
        
        # Get order data from payload
        order_data = payload.get('data', {})
        
        # Get Gemini client
        gemini_client = env['gemini.client'].get_default_client()
        
        # Create comprehensive analysis prompt
        prompt = _create_order_analysis_prompt(order_data)
        
        # Get AI analysis with context
        analysis = gemini_client.ask(
            prompt,
            context={
                'order_id': order_id,
                'customer_id': order.partner_id.id,
                'event': 'order_created_analysis',
                'order_amount': order_data.get('financial', {}).get('amount_total', 0)
            }
        )
        
        # Process and store analysis results
        analysis_result = _process_order_analysis(env, order, analysis, order_data)
        
        # Post analysis message to order
        _post_analysis_message(order, analysis, analysis_result)
        
        # Handle high-value orders
        if analysis_result.get('high_value_flag'):
            _handle_high_value_order(env, order, analysis_result)
        
        # Handle high-risk orders
        if analysis_result.get('risk_level') == 'high':
            _handle_high_risk_order(env, order, analysis_result)
        
        # Log successful analysis
        _logger.info(f'AI analysis completed for order {order.name}: Risk={analysis_result.get("risk_level")}, High-value={analysis_result.get("high_value_flag")}')
        
        return {
            'status': 'success',
            'analysis': analysis,
            'risk_level': analysis_result.get('risk_level'),
            'high_value_flag': analysis_result.get('high_value_flag'),
            'order_amount': order_data.get('financial', {}).get('amount_total', 0)
        }
        
    except Exception as e:
        _logger.error(f'Sales order analysis failed for order {order_id}: {str(e)}')
        return {'status': 'error', 'message': str(e)}


@event_hook(EventTypes.SALE_ORDER_CONFIRMED, priority=10)
def analyze_order_confirmation(env, payload):
    """
    Analyze sales order confirmations and provide follow-up insights
    
    This handler analyzes confirmed orders to provide insights about:
    - Delivery timeline feasibility
    - Resource allocation recommendations
    - Customer communication suggestions
    - Risk factors for order fulfillment
    
    Requirements: 3.1, 3.2, 3.3
    """
    try:
        order_id = payload.get('record_id')
        if not order_id:
            return {'status': 'error', 'message': 'No order ID in payload'}
        
        order = env['sale.order'].browse(order_id)
        if not order.exists():
            return {'status': 'error', 'message': 'Order not found'}
        
        # Get order data from payload
        order_data = payload.get('data', {})
        
        # Get Gemini client
        gemini_client = env['gemini.client'].get_default_client()
        
        # Create confirmation analysis prompt
        prompt = _create_confirmation_analysis_prompt(order_data)
        
        # Get AI analysis
        analysis = gemini_client.ask(
            prompt,
            context={
                'order_id': order_id,
                'event': 'order_confirmation_analysis',
                'confirmation_date': order_data.get('confirmation_date')
            }
        )
        
        # Post confirmation analysis to order
        order.message_post(
            body=f"""
            <div class='alert alert-success'>
                <h4>✅ AI Confirmation Analysis</h4>
                <p>{analysis}</p>
            </div>
            """,
            message_type='comment',
            subtype_xmlid='mail.mt_note'
        )
        
        # Create follow-up activities if needed
        _create_confirmation_followup_activities(env, order, analysis, order_data)
        
        _logger.info(f'Order confirmation analysis completed for {order.name}')
        
        return {
            'status': 'success',
            'analysis': analysis,
            'order_name': order.name,
            'confirmation_date': order_data.get('confirmation_date')
        }
        
    except Exception as e:
        _logger.error(f'Order confirmation analysis failed for order {order_id}: {str(e)}')
        return {'status': 'error', 'message': str(e)}


def _create_order_analysis_prompt(order_data):
    """Create comprehensive analysis prompt for new orders"""
    financial = order_data.get('financial', {})
    customer = order_data.get('customer', {})
    sales = order_data.get('sales', {})
    order_lines = order_data.get('order_lines', [])
    
    prompt = f"""
    Analyze this new sales order and provide comprehensive business insights:

    ORDER SUMMARY:
    - Order: {order_data.get('order_name', 'Unknown')}
    - Total Amount: {financial.get('amount_total', 0)} {financial.get('currency', 'USD')}
    - Items: {len(order_lines)} products
    - Date: {order_data.get('order_date', 'Not specified')}

    CUSTOMER PROFILE:
    - Name: {customer.get('name', 'Unknown')}
    - Type: {'Company' if customer.get('is_company') else 'Individual'}
    - Country: {customer.get('country', 'Not specified')}
    - Industry: {customer.get('industry', 'Not specified')}
    - Credit Limit: {customer.get('credit_limit', 0)}
    - Outstanding: {customer.get('total_receivable', 0)}

    SALES CONTEXT:
    - Salesperson: {sales.get('salesperson', 'Not assigned')}
    - Team: {sales.get('sales_team', 'Not specified')}
    - Source: {sales.get('source', 'Not specified')}

    TOP PRODUCTS:"""
    
    # Add top 3 products by value
    sorted_lines = sorted(order_lines, key=lambda x: x.get('subtotal', 0), reverse=True)
    for i, line in enumerate(sorted_lines[:3], 1):
        prompt += f"""
    {i}. {line.get('product_name', 'Unknown')} - Qty: {line.get('quantity', 0)}, Value: {line.get('subtotal', 0)}"""
    
    prompt += f"""

    ANALYSIS REQUIRED:

    1. RISK ASSESSMENT (respond with exactly "Low Risk", "Medium Risk", or "High Risk"):
       - Evaluate credit risk based on customer outstanding vs credit limit
       - Assess order size relative to customer profile
       - Consider payment terms and customer history indicators

    2. BUSINESS INSIGHTS:
       - Is this order size typical/unusual for this customer type?
       - Product mix analysis and observations
       - Market/industry context if relevant

    3. CUSTOMER RELATIONSHIP:
       - New vs existing customer indicators
       - Growth potential assessment
       - Relationship strength indicators

    4. ACTION RECOMMENDATIONS:
       - Immediate actions needed (if any)
       - Follow-up suggestions
       - Risk mitigation steps
       - Opportunity maximization

    5. PRIORITY ASSESSMENT:
       - Should this order receive special attention?
       - Urgency level for follow-up
       - Resource allocation suggestions

    Provide practical, actionable insights focused on business value and risk management.
    Be specific about recommendations and timelines where applicable.
    """
    
    return prompt


def _create_confirmation_analysis_prompt(order_data):
    """Create analysis prompt for order confirmations"""
    financial = order_data.get('financial', {})
    delivery = order_data.get('delivery', {})
    
    prompt = f"""
    Analyze this confirmed sales order for fulfillment planning:

    CONFIRMED ORDER:
    - Order: {order_data.get('order_name', 'Unknown')}
    - Amount: {financial.get('amount_total', 0)} {financial.get('currency', 'USD')}
    - Confirmation Date: {order_data.get('confirmation_date', 'Today')}
    - Requested Delivery: {delivery.get('requested_date', 'Not specified')}
    - Delivery Location: {delivery.get('delivery_country', 'Not specified')}

    FULFILLMENT ANALYSIS NEEDED:

    1. DELIVERY FEASIBILITY:
       - Timeline assessment for requested delivery date
       - Potential logistics challenges
       - Resource requirements

    2. CUSTOMER COMMUNICATION:
       - Key messages to communicate to customer
       - Proactive updates recommended
       - Expectation management suggestions

    3. INTERNAL COORDINATION:
       - Departments that need notification
       - Critical milestones to track
       - Risk factors for delivery

    4. FOLLOW-UP ACTIONS:
       - Immediate next steps
       - Monitoring checkpoints
       - Escalation triggers

    Focus on practical fulfillment planning and customer success.
    """
    
    return prompt


def _process_order_analysis(env, order, analysis, order_data):
    """Process AI analysis and extract structured insights"""
    try:
        analysis_lower = analysis.lower()
        
        # Extract risk level
        if 'high risk' in analysis_lower:
            risk_level = 'high'
        elif 'medium risk' in analysis_lower:
            risk_level = 'medium'
        else:
            risk_level = 'low'
        
        # Determine high-value flag (configurable threshold)
        high_value_threshold = env['ir.config_parameter'].sudo().get_param(
            'ai_gemini.high_value_threshold', '10000'
        )
        order_amount = order_data.get('financial', {}).get('amount_total', 0)
        high_value_flag = order_amount > float(high_value_threshold)
        
        # Update order with analysis results
        order.write({
            'ai_analysis_done': True,
            'ai_risk_level': risk_level,
            'ai_summary': analysis[:500] + '...' if len(analysis) > 500 else analysis,
            'high_value_flag': high_value_flag,
        })
        
        # Create AI insight record
        env['ai.insight'].create({
            'name': f'Order Analysis: {order.name}',
            'insight_type': 'order_analysis',
            'res_model': 'sale.order',
            'res_id': order.id,
            'insight_data': analysis,
            'confidence_score': 85.0,  # Default confidence
            'status': 'active',
        })
        
        return {
            'risk_level': risk_level,
            'high_value_flag': high_value_flag,
            'order_amount': order_amount
        }
        
    except Exception as e:
        _logger.error(f'Failed to process order analysis for {order.name}: {str(e)}')
        return {'risk_level': 'low', 'high_value_flag': False, 'order_amount': 0}


def _post_analysis_message(order, analysis, analysis_result):
    """Post AI analysis message to the order"""
    risk_level = analysis_result.get('risk_level', 'low')
    high_value = analysis_result.get('high_value_flag', False)
    
    # Choose alert class based on risk level
    alert_class = {
        'low': 'alert-success',
        'medium': 'alert-warning', 
        'high': 'alert-danger'
    }.get(risk_level, 'alert-info')
    
    # Add badges for special flags
    badges = []
    if high_value:
        badges.append('<span class="badge badge-warning">High Value</span>')
    if risk_level == 'high':
        badges.append('<span class="badge badge-danger">High Risk</span>')
    
    badges_html = ' '.join(badges)
    
    message_body = f"""
    <div class='{alert_class}'>
        <h4>🤖 AI Order Analysis {badges_html}</h4>
        <p><strong>Risk Level:</strong> {risk_level.title()}</p>
        <div style='margin-top: 10px;'>
            {analysis}
        </div>
    </div>
    """
    
    order.message_post(
        body=message_body,
        message_type='comment',
        subtype_xmlid='mail.mt_note'
    )


def _handle_high_value_order(env, order, analysis_result):
    """Handle special processing for high-value orders"""
    try:
        # Post high-value alert
        order.message_post(
            body=f"""
            <div class='alert alert-warning'>
                <h4>💰 High-Value Order Alert</h4>
                <p>This order exceeds the high-value threshold and requires management attention.</p>
                <p><strong>Order Amount:</strong> {analysis_result.get('order_amount', 0)} {order.currency_id.name}</p>
            </div>
            """,
            message_type='comment',
            subtype_xmlid='mail.mt_note'
        )
        
        # Create activity for sales manager
        sales_manager = order.team_id.user_id if order.team_id and order.team_id.user_id else order.user_id
        if sales_manager:
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_meeting').id,
                'summary': f'High-value order review: {order.name}',
                'note': f'This high-value order requires management review.\n\nOrder: {order.name}\nAmount: {analysis_result.get("order_amount", 0)} {order.currency_id.name}\nCustomer: {order.partner_id.name}',
                'res_id': order.id,
                'res_model_id': env.ref('sale.model_sale_order').id,
                'user_id': sales_manager.id,
            })
        
        _logger.info(f'High-value order processing completed for {order.name}')
        
    except Exception as e:
        _logger.error(f'Failed to handle high-value order {order.name}: {str(e)}')


def _handle_high_risk_order(env, order, analysis_result):
    """Handle special processing for high-risk orders"""
    try:
        # Create urgent activity for salesperson
        assignee = order.user_id if order.user_id else env.user
        
        env['mail.activity'].create({
            'activity_type_id': env.ref('mail.mail_activity_data_call').id,
            'summary': f'URGENT: High-risk order requires immediate attention - {order.name}',
            'note': f'AI analysis flagged this order as HIGH RISK. Immediate review required.\n\nOrder: {order.name}\nCustomer: {order.partner_id.name}\nAmount: {analysis_result.get("order_amount", 0)} {order.currency_id.name}\n\nPlease review customer credit status, payment terms, and order details immediately.',
            'res_id': order.id,
            'res_model_id': env.ref('sale.model_sale_order').id,
            'user_id': assignee.id,
            'date_deadline': env.context.get('today', order.date_order.date()),  # Due today
        })
        
        # Also notify sales manager if different from salesperson
        if order.team_id and order.team_id.user_id and order.team_id.user_id != assignee:
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_call').id,
                'summary': f'High-risk order alert - {order.name}',
                'note': f'Team member {assignee.name} has a high-risk order that may need management support.\n\nOrder: {order.name}\nCustomer: {order.partner_id.name}',
                'res_id': order.id,
                'res_model_id': env.ref('sale.model_sale_order').id,
                'user_id': order.team_id.user_id.id,
            })
        
        _logger.warning(f'High-risk order flagged: {order.name} - Activities created for immediate attention')
        
    except Exception as e:
        _logger.error(f'Failed to handle high-risk order {order.name}: {str(e)}')


def _create_confirmation_followup_activities(env, order, analysis, order_data):
    """Create follow-up activities based on confirmation analysis"""
    try:
        analysis_lower = analysis.lower()
        
        # Check for delivery concerns
        if any(keyword in analysis_lower for keyword in ['delivery risk', 'timeline concern', 'logistics challenge']):
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_todo').id,
                'summary': f'Review delivery timeline for {order.name}',
                'note': f'AI analysis identified potential delivery concerns.\n\nOrder: {order.name}\nRequested Date: {order_data.get("delivery", {}).get("requested_date", "Not specified")}\n\nPlease coordinate with logistics team.',
                'res_id': order.id,
                'res_model_id': env.ref('sale.model_sale_order').id,
                'user_id': order.user_id.id if order.user_id else env.user.id,
            })
        
        # Check for customer communication needs
        if any(keyword in analysis_lower for keyword in ['communicate', 'update customer', 'notify']):
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_call').id,
                'summary': f'Customer communication for {order.name}',
                'note': f'AI recommends proactive customer communication.\n\nOrder: {order.name}\nCustomer: {order.partner_id.name}',
                'res_id': order.id,
                'res_model_id': env.ref('sale.model_sale_order').id,
                'user_id': order.user_id.id if order.user_id else env.user.id,
            })
        
    except Exception as e:
        _logger.error(f'Failed to create confirmation follow-up activities for {order.name}: {str(e)}')