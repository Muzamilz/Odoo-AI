# -*- coding: utf-8 -*-

"""
Additional Business Event Handlers

This module contains event hook handlers for various business events including:
- Invoice overdue notifications with AI analysis
- Inventory level monitoring and reorder suggestions
- Project task completion analysis
- Employee onboarding automation hooks
"""

import logging
from datetime import date, timedelta
from odoo.addons.ai_gemini.event_hooks import event_hook, EventTypes

_logger = logging.getLogger(__name__)


@event_hook(EventTypes.ACCOUNT_INVOICE_OVERDUE, priority=10)
def analyze_overdue_invoice(env, payload):
    """
    Analyze overdue invoices and provide collection insights
    
    This handler provides AI-powered analysis for overdue invoices including:
    - Collection priority assessment
    - Customer risk analysis
    - Recommended collection strategies
    - Communication templates
    
    Requirements: 6.3, 6.4
    """
    try:
        invoice_id = payload.get('record_id')
        if not invoice_id:
            return {'status': 'error', 'message': 'No invoice ID in payload'}
        
        invoice = env['account.move'].browse(invoice_id)
        if not invoice.exists():
            return {'status': 'error', 'message': 'Invoice not found'}
        
        # Calculate overdue information
        days_overdue = 0
        if invoice.invoice_date_due:
            days_overdue = (date.today() - invoice.invoice_date_due).days
        
        # Get invoice data from payload or prepare it
        invoice_data = payload.get('data', {}) or _prepare_invoice_data_for_ai(invoice, days_overdue)
        
        # Get Gemini client
        gemini_client = env['gemini.client'].get_default_client()
        
        # Create collection analysis prompt
        prompt = _create_collection_analysis_prompt(invoice_data, days_overdue)
        
        # Get AI analysis
        analysis = gemini_client.ask(
            prompt,
            context={
                'invoice_id': invoice_id,
                'customer_id': invoice.partner_id.id,
                'event': 'overdue_invoice_analysis',
                'days_overdue': days_overdue
            }
        )
        
        # Process collection analysis
        collection_result = _process_collection_analysis(env, invoice, analysis, days_overdue)
        
        # Post analysis to invoice
        _post_collection_analysis_message(invoice, analysis, collection_result, days_overdue)
        
        # Handle severely overdue invoices
        if days_overdue > 60:  # Configurable threshold
            _handle_severely_overdue_invoice(env, invoice, collection_result, days_overdue)
        
        # Create collection activities
        _create_collection_activities(env, invoice, analysis, collection_result, days_overdue)
        
        _logger.info(f'Overdue invoice analysis completed for {invoice.name}: {days_overdue} days overdue')
        
        return {
            'status': 'success',
            'analysis': analysis,
            'days_overdue': days_overdue,
            'collection_priority': collection_result.get('priority'),
            'amount': invoice.amount_total
        }
        
    except Exception as e:
        _logger.error(f'Overdue invoice analysis failed for invoice {invoice_id}: {str(e)}')
        return {'status': 'error', 'message': str(e)}


@event_hook(EventTypes.STOCK_LEVEL_LOW, priority=10)
def analyze_low_stock_levels(env, payload):
    """
    Analyze low stock levels and provide reorder suggestions
    
    This handler provides AI analysis for inventory management including:
    - Reorder quantity recommendations
    - Supplier analysis and selection
    - Demand forecasting insights
    - Cost optimization suggestions
    
    Requirements: 6.3, 6.4
    """
    try:
        product_id = payload.get('record_id')
        if not product_id:
            return {'status': 'error', 'message': 'No product ID in payload'}
        
        product = env['product.product'].browse(product_id)
        if not product.exists():
            return {'status': 'error', 'message': 'Product not found'}
        
        # Get stock data from payload or prepare it
        stock_data = payload.get('data', {}) or _prepare_stock_data_for_ai(env, product)
        
        # Get Gemini client
        gemini_client = env['gemini.client'].get_default_client()
        
        # Create inventory analysis prompt
        prompt = _create_inventory_analysis_prompt(stock_data)
        
        # Get AI analysis
        analysis = gemini_client.ask(
            prompt,
            context={
                'product_id': product_id,
                'event': 'low_stock_analysis',
                'current_qty': stock_data.get('current_qty', 0)
            }
        )
        
        # Process inventory analysis
        inventory_result = _process_inventory_analysis(env, product, analysis, stock_data)
        
        # Post analysis to product or create internal note
        _post_inventory_analysis_message(env, product, analysis, inventory_result)
        
        # Create reorder activities if needed
        if inventory_result.get('reorder_recommended'):
            _create_reorder_activities(env, product, inventory_result)
        
        _logger.info(f'Low stock analysis completed for {product.name}: Current qty {stock_data.get("current_qty", 0)}')
        
        return {
            'status': 'success',
            'analysis': analysis,
            'current_qty': stock_data.get('current_qty', 0),
            'reorder_recommended': inventory_result.get('reorder_recommended'),
            'suggested_qty': inventory_result.get('suggested_qty')
        }
        
    except Exception as e:
        _logger.error(f'Low stock analysis failed for product {product_id}: {str(e)}')
        return {'status': 'error', 'message': str(e)}


@event_hook(EventTypes.PROJECT_TASK_COMPLETED, priority=10)
def analyze_task_completion(env, payload):
    """
    Analyze completed project tasks for insights and improvements
    
    This handler provides analysis of completed tasks including:
    - Performance assessment vs. estimates
    - Resource utilization insights
    - Process improvement recommendations
    - Team productivity analysis
    
    Requirements: 6.3, 6.4
    """
    try:
        task_id = payload.get('record_id')
        if not task_id:
            return {'status': 'error', 'message': 'No task ID in payload'}
        
        task = env['project.task'].browse(task_id)
        if not task.exists():
            return {'status': 'error', 'message': 'Task not found'}
        
        # Get task data from payload or prepare it
        task_data = payload.get('data', {}) or _prepare_task_data_for_ai(task)
        
        # Get Gemini client
        gemini_client = env['gemini.client'].get_default_client()
        
        # Create task completion analysis prompt
        prompt = _create_task_completion_prompt(task_data)
        
        # Get AI analysis
        analysis = gemini_client.ask(
            prompt,
            context={
                'task_id': task_id,
                'project_id': task.project_id.id if task.project_id else None,
                'event': 'task_completion_analysis'
            }
        )
        
        # Process task completion analysis
        completion_result = _process_task_completion_analysis(env, task, analysis, task_data)
        
        # Post analysis to task
        _post_task_completion_message(task, analysis, completion_result)
        
        # Handle significant variances
        if completion_result.get('significant_variance'):
            _handle_task_variance(env, task, completion_result)
        
        _logger.info(f'Task completion analysis completed for {task.name}')
        
        return {
            'status': 'success',
            'analysis': analysis,
            'variance_percentage': completion_result.get('variance_percentage'),
            'performance_rating': completion_result.get('performance_rating')
        }
        
    except Exception as e:
        _logger.error(f'Task completion analysis failed for task {task_id}: {str(e)}')
        return {'status': 'error', 'message': str(e)}


@event_hook(EventTypes.HR_EMPLOYEE_CREATED, priority=10)
def analyze_employee_onboarding(env, payload):
    """
    Analyze new employee onboarding and provide automation
    
    This handler provides AI-powered onboarding assistance including:
    - Onboarding checklist generation
    - Role-specific training recommendations
    - Team integration suggestions
    - Equipment and access requirements
    
    Requirements: 6.3, 6.4
    """
    try:
        employee_id = payload.get('record_id')
        if not employee_id:
            return {'status': 'error', 'message': 'No employee ID in payload'}
        
        employee = env['hr.employee'].browse(employee_id)
        if not employee.exists():
            return {'status': 'error', 'message': 'Employee not found'}
        
        # Get employee data from payload or prepare it
        employee_data = payload.get('data', {}) or _prepare_employee_data_for_ai(employee)
        
        # Get Gemini client
        gemini_client = env['gemini.client'].get_default_client()
        
        # Create onboarding analysis prompt
        prompt = _create_onboarding_analysis_prompt(employee_data)
        
        # Get AI analysis
        analysis = gemini_client.ask(
            prompt,
            context={
                'employee_id': employee_id,
                'department_id': employee.department_id.id if employee.department_id else None,
                'event': 'employee_onboarding_analysis'
            }
        )
        
        # Process onboarding analysis
        onboarding_result = _process_onboarding_analysis(env, employee, analysis, employee_data)
        
        # Post analysis to employee record
        _post_onboarding_analysis_message(employee, analysis, onboarding_result)
        
        # Create onboarding activities
        _create_onboarding_activities(env, employee, onboarding_result)
        
        _logger.info(f'Employee onboarding analysis completed for {employee.name}')
        
        return {
            'status': 'success',
            'analysis': analysis,
            'onboarding_tasks': len(onboarding_result.get('tasks', [])),
            'department': employee.department_id.name if employee.department_id else 'No Department'
        }
        
    except Exception as e:
        _logger.error(f'Employee onboarding analysis failed for employee {employee_id}: {str(e)}')
        return {'status': 'error', 'message': str(e)}


# Helper functions for data preparation and processing

def _prepare_invoice_data_for_ai(invoice, days_overdue):
    """Prepare invoice data for AI analysis"""
    customer = invoice.partner_id
    
    return {
        'invoice_number': invoice.name,
        'amount': invoice.amount_total,
        'currency': invoice.currency_id.name,
        'due_date': invoice.invoice_date_due,
        'days_overdue': days_overdue,
        'customer': {
            'name': customer.name,
            'credit_limit': customer.credit_limit,
            'total_due': customer.credit,
            'payment_terms': customer.property_payment_term_id.name if customer.property_payment_term_id else None,
        },
        'payment_terms': invoice.invoice_payment_term_id.name if invoice.invoice_payment_term_id else None,
    }


def _prepare_stock_data_for_ai(env, product):
    """Prepare stock data for AI analysis"""
    # Get current stock levels
    stock_quant = env['stock.quant'].search([('product_id', '=', product.id)], limit=1)
    current_qty = sum(env['stock.quant'].search([('product_id', '=', product.id)]).mapped('quantity'))
    
    # Get recent sales data
    recent_sales = env['sale.order.line'].search([
        ('product_id', '=', product.id),
        ('order_id.date_order', '>=', date.today() - timedelta(days=90))
    ])
    
    return {
        'product_name': product.name,
        'current_qty': current_qty,
        'reorder_point': getattr(product, 'reordering_min_qty', 0),
        'reorder_qty': getattr(product, 'reordering_max_qty', 0),
        'cost': product.standard_price,
        'recent_sales_qty': sum(recent_sales.mapped('product_uom_qty')),
        'recent_sales_count': len(recent_sales),
        'supplier': product.seller_ids[0].name.name if product.seller_ids else None,
    }


def _prepare_task_data_for_ai(task):
    """Prepare task data for AI analysis"""
    planned_hours = task.planned_hours or 0
    effective_hours = sum(task.timesheet_ids.mapped('unit_amount'))
    
    return {
        'task_name': task.name,
        'project': task.project_id.name if task.project_id else None,
        'assignee': task.user_ids[0].name if task.user_ids else None,
        'planned_hours': planned_hours,
        'actual_hours': effective_hours,
        'variance_hours': effective_hours - planned_hours,
        'variance_percentage': ((effective_hours - planned_hours) / planned_hours * 100) if planned_hours > 0 else 0,
        'priority': task.priority,
        'stage': task.stage_id.name if task.stage_id else None,
    }


def _prepare_employee_data_for_ai(employee):
    """Prepare employee data for AI analysis"""
    return {
        'name': employee.name,
        'job_title': employee.job_title or 'Not specified',
        'department': employee.department_id.name if employee.department_id else None,
        'manager': employee.parent_id.name if employee.parent_id else None,
        'work_location': employee.work_location_id.name if employee.work_location_id else None,
        'contract_type': employee.contract_id.name if employee.contract_id else None,
        'start_date': employee.contract_id.date_start if employee.contract_id else None,
    }


def _create_collection_analysis_prompt(invoice_data, days_overdue):
    """Create collection analysis prompt"""
    return f"""
    Analyze this overdue invoice for collection strategy:

    INVOICE DETAILS:
    - Invoice: {invoice_data['invoice_number']}
    - Amount: {invoice_data['amount']} {invoice_data['currency']}
    - Days Overdue: {days_overdue}
    - Due Date: {invoice_data['due_date']}

    CUSTOMER PROFILE:
    - Customer: {invoice_data['customer']['name']}
    - Credit Limit: {invoice_data['customer']['credit_limit']}
    - Total Outstanding: {invoice_data['customer']['total_due']}
    - Payment Terms: {invoice_data['customer']['payment_terms']}

    COLLECTION ANALYSIS REQUIRED:

    1. COLLECTION PRIORITY (High/Medium/Low):
       - Assess urgency based on amount and days overdue
       - Consider customer payment history and credit status

    2. RECOMMENDED APPROACH:
       - Communication strategy (email, phone, formal notice)
       - Timeline for escalation
       - Negotiation options (payment plans, discounts)

    3. RISK ASSESSMENT:
       - Likelihood of collection
       - Customer relationship impact
       - Legal action considerations

    4. NEXT STEPS:
       - Immediate actions required
       - Follow-up schedule
       - Documentation needs

    Provide practical collection strategies focused on maximizing recovery while preserving customer relationships.
    """


def _create_inventory_analysis_prompt(stock_data):
    """Create inventory analysis prompt"""
    return f"""
    Analyze this low stock situation and provide reorder recommendations:

    PRODUCT DETAILS:
    - Product: {stock_data['product_name']}
    - Current Stock: {stock_data['current_qty']}
    - Reorder Point: {stock_data['reorder_point']}
    - Standard Reorder Qty: {stock_data['reorder_qty']}
    - Unit Cost: {stock_data['cost']}

    DEMAND ANALYSIS:
    - Recent Sales (90 days): {stock_data['recent_sales_qty']} units
    - Sales Transactions: {stock_data['recent_sales_count']}
    - Primary Supplier: {stock_data['supplier']}

    INVENTORY ANALYSIS REQUIRED:

    1. REORDER RECOMMENDATION (Yes/No):
       - Should we reorder now?
       - Optimal reorder quantity
       - Timing considerations

    2. DEMAND FORECAST:
       - Expected demand based on recent sales
       - Seasonal or trend considerations
       - Safety stock recommendations

    3. COST OPTIMIZATION:
       - Bulk purchase opportunities
       - Supplier negotiation points
       - Carrying cost vs. stockout risk

    4. SUPPLY CHAIN INSIGHTS:
       - Lead time considerations
       - Alternative suppliers
       - Risk mitigation strategies

    Focus on practical inventory management recommendations that balance cost and service levels.
    """


def _create_task_completion_prompt(task_data):
    """Create task completion analysis prompt"""
    return f"""
    Analyze this completed project task for performance insights:

    TASK DETAILS:
    - Task: {task_data['task_name']}
    - Project: {task_data['project']}
    - Assignee: {task_data['assignee']}
    - Priority: {task_data['priority']}

    PERFORMANCE METRICS:
    - Planned Hours: {task_data['planned_hours']}
    - Actual Hours: {task_data['actual_hours']}
    - Variance: {task_data['variance_hours']} hours ({task_data['variance_percentage']:.1f}%)

    PERFORMANCE ANALYSIS REQUIRED:

    1. PERFORMANCE ASSESSMENT:
       - On-time/over-time evaluation
       - Efficiency rating
       - Quality indicators

    2. VARIANCE ANALYSIS:
       - Reasons for time variance
       - Estimation accuracy
       - Process improvements needed

    3. LESSONS LEARNED:
       - What went well
       - Areas for improvement
       - Best practices identified

    4. RECOMMENDATIONS:
       - Future estimation guidelines
       - Process optimizations
       - Training or support needs
       - Recognition opportunities

    Provide actionable insights for project management and team development.
    """


def _create_onboarding_analysis_prompt(employee_data):
    """Create employee onboarding analysis prompt"""
    return f"""
    Create an onboarding plan for this new employee:

    EMPLOYEE DETAILS:
    - Name: {employee_data['name']}
    - Position: {employee_data['job_title']}
    - Department: {employee_data['department']}
    - Manager: {employee_data['manager']}
    - Start Date: {employee_data['start_date']}

    ONBOARDING PLAN REQUIRED:

    1. FIRST WEEK PRIORITIES:
       - Essential setup tasks
       - Key introductions
       - Initial training modules

    2. ROLE-SPECIFIC REQUIREMENTS:
       - Job-specific training
       - System access needs
       - Equipment requirements

    3. INTEGRATION ACTIVITIES:
       - Team meetings
       - Mentorship assignments
       - Social integration

    4. 30/60/90 DAY MILESTONES:
       - Learning objectives
       - Performance checkpoints
       - Feedback sessions

    Provide a comprehensive onboarding checklist that ensures smooth integration and early productivity.
    """


# Processing functions for analysis results

def _process_collection_analysis(env, invoice, analysis, days_overdue):
    """Process collection analysis results"""
    analysis_lower = analysis.lower()
    
    # Determine priority
    priority = 'medium'
    if 'high priority' in analysis_lower or days_overdue > 60:
        priority = 'high'
    elif 'low priority' in analysis_lower or days_overdue < 15:
        priority = 'low'
    
    return {'priority': priority}


def _process_inventory_analysis(env, product, analysis, stock_data):
    """Process inventory analysis results"""
    analysis_lower = analysis.lower()
    
    # Check for reorder recommendation
    reorder_recommended = 'yes' in analysis_lower and 'reorder' in analysis_lower
    
    # Extract suggested quantity if mentioned
    import re
    qty_matches = re.findall(r'(\d+)\s*(?:units?|pieces?|qty)', analysis_lower)
    suggested_qty = int(qty_matches[0]) if qty_matches else stock_data.get('reorder_qty', 0)
    
    return {
        'reorder_recommended': reorder_recommended,
        'suggested_qty': suggested_qty
    }


def _process_task_completion_analysis(env, task, analysis, task_data):
    """Process task completion analysis results"""
    variance_percentage = task_data.get('variance_percentage', 0)
    
    # Determine performance rating
    if abs(variance_percentage) <= 10:
        performance_rating = 'excellent'
    elif abs(variance_percentage) <= 25:
        performance_rating = 'good'
    else:
        performance_rating = 'needs_improvement'
    
    return {
        'variance_percentage': variance_percentage,
        'performance_rating': performance_rating,
        'significant_variance': abs(variance_percentage) > 25
    }


def _process_onboarding_analysis(env, employee, analysis, employee_data):
    """Process onboarding analysis results"""
    # Extract tasks from analysis (simplified)
    tasks = []
    if 'setup' in analysis.lower():
        tasks.append('System setup and access')
    if 'training' in analysis.lower():
        tasks.append('Role-specific training')
    if 'introduction' in analysis.lower():
        tasks.append('Team introductions')
    
    return {'tasks': tasks}


# Message posting functions

def _post_collection_analysis_message(invoice, analysis, collection_result, days_overdue):
    """Post collection analysis message to invoice"""
    priority = collection_result.get('priority', 'medium')
    alert_class = {
        'high': 'alert-danger',
        'medium': 'alert-warning',
        'low': 'alert-info'
    }.get(priority, 'alert-warning')
    
    message_body = f"""
    <div class='{alert_class}'>
        <h4>💰 AI Collection Analysis</h4>
        <p><strong>Days Overdue:</strong> {days_overdue}</p>
        <p><strong>Priority:</strong> {priority.title()}</p>
        <div style='margin-top: 10px;'>
            {analysis}
        </div>
    </div>
    """
    
    invoice.message_post(
        body=message_body,
        message_type='comment',
        subtype_xmlid='mail.mt_note'
    )


def _post_inventory_analysis_message(env, product, analysis, inventory_result):
    """Post inventory analysis as internal note"""
    # Create a note in the product or use chatter if available
    try:
        product.message_post(
            body=f"""
            <div class='alert alert-warning'>
                <h4>📦 AI Inventory Analysis</h4>
                <p><strong>Reorder Recommended:</strong> {'Yes' if inventory_result.get('reorder_recommended') else 'No'}</p>
                <div style='margin-top: 10px;'>
                    {analysis}
                </div>
            </div>
            """,
            message_type='comment',
            subtype_xmlid='mail.mt_note'
        )
    except Exception:
        # If product doesn't have chatter, log it
        _logger.info(f'Inventory analysis for {product.name}: {analysis[:200]}...')


def _post_task_completion_message(task, analysis, completion_result):
    """Post task completion analysis message"""
    performance = completion_result.get('performance_rating', 'good')
    alert_class = {
        'excellent': 'alert-success',
        'good': 'alert-info',
        'needs_improvement': 'alert-warning'
    }.get(performance, 'alert-info')
    
    message_body = f"""
    <div class='{alert_class}'>
        <h4>✅ AI Task Completion Analysis</h4>
        <p><strong>Performance:</strong> {performance.replace('_', ' ').title()}</p>
        <p><strong>Variance:</strong> {completion_result.get('variance_percentage', 0):.1f}%</p>
        <div style='margin-top: 10px;'>
            {analysis}
        </div>
    </div>
    """
    
    task.message_post(
        body=message_body,
        message_type='comment',
        subtype_xmlid='mail.mt_note'
    )


def _post_onboarding_analysis_message(employee, analysis, onboarding_result):
    """Post onboarding analysis message to employee"""
    message_body = f"""
    <div class='alert alert-success'>
        <h4>🎯 AI Onboarding Plan</h4>
        <p><strong>Onboarding Tasks:</strong> {len(onboarding_result.get('tasks', []))}</p>
        <div style='margin-top: 10px;'>
            {analysis}
        </div>
    </div>
    """
    
    employee.message_post(
        body=message_body,
        message_type='comment',
        subtype_xmlid='mail.mt_note'
    )


# Activity creation functions

def _handle_severely_overdue_invoice(env, invoice, collection_result, days_overdue):
    """Handle severely overdue invoices"""
    try:
        env['mail.activity'].create({
            'activity_type_id': env.ref('mail.mail_activity_data_call').id,
            'summary': f'URGENT: Severely overdue invoice - {invoice.name}',
            'note': f'Invoice is {days_overdue} days overdue. Immediate collection action required.\n\nAmount: {invoice.amount_total} {invoice.currency_id.name}\nCustomer: {invoice.partner_id.name}',
            'res_id': invoice.id,
            'res_model_id': env.ref('account.model_account_move').id,
            'user_id': invoice.invoice_user_id.id if invoice.invoice_user_id else env.user.id,
            'date_deadline': date.today(),
        })
    except Exception as e:
        _logger.error(f'Failed to create severely overdue activity: {str(e)}')


def _create_collection_activities(env, invoice, analysis, collection_result, days_overdue):
    """Create collection follow-up activities"""
    try:
        if 'call' in analysis.lower():
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_call').id,
                'summary': f'Collection call for {invoice.name}',
                'note': f'Follow up on overdue invoice ({days_overdue} days).\n\nCustomer: {invoice.partner_id.name}\nAmount: {invoice.amount_total}',
                'res_id': invoice.id,
                'res_model_id': env.ref('account.model_account_move').id,
                'user_id': invoice.invoice_user_id.id if invoice.invoice_user_id else env.user.id,
            })
    except Exception as e:
        _logger.error(f'Failed to create collection activities: {str(e)}')


def _create_reorder_activities(env, product, inventory_result):
    """Create reorder activities for low stock"""
    try:
        # Find purchasing manager or use current user
        purchasing_user = env.ref('purchase.group_purchase_manager').users[:1]
        user_id = purchasing_user.id if purchasing_user else env.user.id
        
        env['mail.activity'].create({
            'activity_type_id': env.ref('mail.mail_activity_data_todo').id,
            'summary': f'Reorder stock for {product.name}',
            'note': f'AI recommends reordering this product.\n\nSuggested Quantity: {inventory_result.get("suggested_qty", 0)}\nCurrent Stock: Low',
            'res_id': product.id,
            'res_model_id': env.ref('product.model_product_product').id,
            'user_id': user_id,
        })
    except Exception as e:
        _logger.error(f'Failed to create reorder activity: {str(e)}')


def _handle_task_variance(env, task, completion_result):
    """Handle tasks with significant variance"""
    try:
        if task.project_id and task.project_id.user_id:
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_todo').id,
                'summary': f'Review task estimation variance - {task.name}',
                'note': f'Task completed with {completion_result.get("variance_percentage", 0):.1f}% variance from estimate.\n\nConsider reviewing estimation process for similar tasks.',
                'res_id': task.id,
                'res_model_id': env.ref('project.model_project_task').id,
                'user_id': task.project_id.user_id.id,
            })
    except Exception as e:
        _logger.error(f'Failed to create variance review activity: {str(e)}')


def _create_onboarding_activities(env, employee, onboarding_result):
    """Create onboarding activities for new employee"""
    try:
        # Create activities for HR and manager
        hr_users = env.ref('hr.group_hr_manager').users
        manager = employee.parent_id
        
        if hr_users:
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_todo').id,
                'summary': f'Complete onboarding setup for {employee.name}',
                'note': f'New employee onboarding checklist:\n\n' + '\n'.join([f'- {task}' for task in onboarding_result.get('tasks', [])]),
                'res_id': employee.id,
                'res_model_id': env.ref('hr.model_hr_employee').id,
                'user_id': hr_users[0].id,
            })
        
        if manager:
            env['mail.activity'].create({
                'activity_type_id': env.ref('mail.mail_activity_data_meeting').id,
                'summary': f'Welcome meeting with new team member {employee.name}',
                'note': f'Schedule welcome meeting and team introduction for new employee.',
                'res_id': employee.id,
                'res_model_id': env.ref('hr.model_hr_employee').id,
                'user_id': manager.user_id.id if manager.user_id else env.user.id,
            })
    except Exception as e:
        _logger.error(f'Failed to create onboarding activities: {str(e)}')