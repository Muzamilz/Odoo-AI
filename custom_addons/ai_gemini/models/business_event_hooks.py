# -*- coding: utf-8 -*-

import logging
from datetime import date, timedelta
from odoo import models, fields, api, _
from odoo.exceptions import UserError
from ..event_hooks import create_event_payload, EventTypes

_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _check_overdue_invoices(self):
        """Check for overdue invoices and trigger events"""
        # Find invoices that became overdue today
        overdue_invoices = self.search([
            ('move_type', 'in', ['out_invoice', 'out_refund']),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ['not_paid', 'partial']),
            ('invoice_date_due', '=', date.today() - timedelta(days=1)),  # Became overdue yesterday
        ])
        
        for invoice in overdue_invoices:
            self._trigger_overdue_invoice_event(invoice)
    
    def _trigger_overdue_invoice_event(self, invoice):
        """Trigger overdue invoice event"""
        try:
            days_overdue = (date.today() - invoice.invoice_date_due).days if invoice.invoice_date_due else 0
            
            # Prepare invoice data
            invoice_data = {
                'invoice_number': invoice.name,
                'amount': invoice.amount_total,
                'currency': invoice.currency_id.name,
                'due_date': invoice.invoice_date_due,
                'days_overdue': days_overdue,
                'customer': {
                    'name': invoice.partner_id.name,
                    'credit_limit': invoice.partner_id.credit_limit,
                    'total_due': invoice.partner_id.credit,
                },
            }
            
            # Create event payload
            payload = create_event_payload(
                model_name='account.move',
                record_id=invoice.id,
                data=invoice_data,
                user_id=self.env.user.id,
                event_type='overdue'
            )
            
            # Trigger the event
            hook_manager = self.env['event.hook.manager'].search([('active', '=', True)], limit=1)
            if hook_manager:
                result = hook_manager.trigger_event(EventTypes.ACCOUNT_INVOICE_OVERDUE, payload)
                _logger.info(f'Overdue invoice event triggered for {invoice.name}: {result.get("status")}')
                
        except Exception as e:
            _logger.error(f'Failed to trigger overdue invoice event for {invoice.name}: {str(e)}')


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def _check_low_stock_levels(self):
        """Check for low stock levels and trigger events"""
        # Find products with low stock
        products_to_check = self.search([
            ('type', '=', 'product'),  # Only stockable products
            ('active', '=', True),
        ])
        
        for product in products_to_check:
            current_qty = sum(self.env['stock.quant'].search([
                ('product_id', '=', product.id),
                ('location_id.usage', '=', 'internal')
            ]).mapped('quantity'))
            
            # Check if below reorder point (if configured)
            reorder_point = getattr(product, 'reordering_min_qty', 0)
            if reorder_point > 0 and current_qty <= reorder_point:
                self._trigger_low_stock_event(product, current_qty)
    
    def _trigger_low_stock_event(self, product, current_qty):
        """Trigger low stock event"""
        try:
            # Get recent sales data
            recent_sales = self.env['sale.order.line'].search([
                ('product_id', '=', product.id),
                ('order_id.date_order', '>=', date.today() - timedelta(days=90))
            ])
            
            # Prepare stock data
            stock_data = {
                'product_name': product.name,
                'current_qty': current_qty,
                'reorder_point': getattr(product, 'reordering_min_qty', 0),
                'reorder_qty': getattr(product, 'reordering_max_qty', 0),
                'cost': product.standard_price,
                'recent_sales_qty': sum(recent_sales.mapped('product_uom_qty')),
                'recent_sales_count': len(recent_sales),
                'supplier': product.seller_ids[0].name.name if product.seller_ids else None,
            }
            
            # Create event payload
            payload = create_event_payload(
                model_name='product.product',
                record_id=product.id,
                data=stock_data,
                user_id=self.env.user.id,
                event_type='low_stock'
            )
            
            # Trigger the event
            hook_manager = self.env['event.hook.manager'].search([('active', '=', True)], limit=1)
            if hook_manager:
                result = hook_manager.trigger_event(EventTypes.STOCK_LEVEL_LOW, payload)
                _logger.info(f'Low stock event triggered for {product.name}: {result.get("status")}')
                
        except Exception as e:
            _logger.error(f'Failed to trigger low stock event for {product.name}: {str(e)}')


class ProjectTask(models.Model):
    _inherit = 'project.task'

    def write(self, vals):
        """Override write to detect task completion"""
        # Track completed tasks
        completed_tasks = []
        
        if 'stage_id' in vals:
            for task in self:
                new_stage = self.env['project.task.type'].browse(vals['stage_id'])
                if new_stage and new_stage.fold and not task.stage_id.fold:
                    # Task moved to a folded (completed) stage
                    completed_tasks.append(task)
        
        # Perform the write operation
        result = super().write(vals)
        
        # Trigger completion events
        for task in completed_tasks:
            self._trigger_task_completion_event(task)
        
        return result

    def _trigger_task_completion_event(self, task):
        """Trigger task completion event"""
        try:
            # Calculate task metrics
            planned_hours = task.planned_hours or 0
            effective_hours = sum(task.timesheet_ids.mapped('unit_amount'))
            
            # Prepare task data
            task_data = {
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
            
            # Create event payload
            payload = create_event_payload(
                model_name='project.task',
                record_id=task.id,
                data=task_data,
                user_id=self.env.user.id,
                event_type='completed'
            )
            
            # Trigger the event
            hook_manager = self.env['event.hook.manager'].search([('active', '=', True)], limit=1)
            if hook_manager:
                result = hook_manager.trigger_event(EventTypes.PROJECT_TASK_COMPLETED, payload)
                _logger.info(f'Task completion event triggered for {task.name}: {result.get("status")}')
                
        except Exception as e:
            _logger.error(f'Failed to trigger task completion event for {task.name}: {str(e)}')


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    @api.model
    def create(self, vals):
        """Override create to trigger employee onboarding event"""
        # Create the employee first
        employee = super().create(vals)
        
        # Trigger onboarding event
        self._trigger_employee_onboarding_event(employee)
        
        return employee

    def _trigger_employee_onboarding_event(self, employee):
        """Trigger employee onboarding event"""
        try:
            # Prepare employee data
            employee_data = {
                'name': employee.name,
                'job_title': employee.job_title or 'Not specified',
                'department': employee.department_id.name if employee.department_id else None,
                'manager': employee.parent_id.name if employee.parent_id else None,
                'work_location': employee.work_location_id.name if employee.work_location_id else None,
                'contract_type': employee.contract_id.name if employee.contract_id else None,
                'start_date': employee.contract_id.date_start if employee.contract_id else None,
            }
            
            # Create event payload
            payload = create_event_payload(
                model_name='hr.employee',
                record_id=employee.id,
                data=employee_data,
                user_id=self.env.user.id,
                event_type='created'
            )
            
            # Trigger the event
            hook_manager = self.env['event.hook.manager'].search([('active', '=', True)], limit=1)
            if hook_manager:
                result = hook_manager.trigger_event(EventTypes.HR_EMPLOYEE_CREATED, payload)
                _logger.info(f'Employee onboarding event triggered for {employee.name}: {result.get("status")}')
                
        except Exception as e:
            _logger.error(f'Failed to trigger employee onboarding event for {employee.name}: {str(e)}')


class IrCron(models.Model):
    _inherit = 'ir.cron'

    @api.model
    def _setup_ai_event_cron_jobs(self):
        """Setup cron jobs for AI event monitoring"""
        
        # Overdue invoice check (daily)
        self.env.ref('ai_gemini.cron_check_overdue_invoices', raise_if_not_found=False) or self.create({
            'name': 'AI Gemini: Check Overdue Invoices',
            'model_id': self.env.ref('account.model_account_move').id,
            'code': 'model._check_overdue_invoices()',
            'interval_number': 1,
            'interval_type': 'days',
            'numbercall': -1,
            'active': True,
        })
        
        # Low stock check (daily)
        self.env.ref('ai_gemini.cron_check_low_stock', raise_if_not_found=False) or self.create({
            'name': 'AI Gemini: Check Low Stock Levels',
            'model_id': self.env.ref('product.model_product_product').id,
            'code': 'model._check_low_stock_levels()',
            'interval_number': 1,
            'interval_type': 'days',
            'numbercall': -1,
            'active': True,
        })