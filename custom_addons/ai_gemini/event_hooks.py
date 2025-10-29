# -*- coding: utf-8 -*-

"""
Event Hook System for AI Gemini Integration

This module provides decorators and utilities for creating event-driven AI responses
in the Odoo ERP system. It allows developers to easily register handlers that respond
to business events with AI-powered automation.

Usage:
    from odoo.addons.ai_gemini.event_hooks import event_hook
    
    @event_hook('sale.order.created')
    def analyze_new_order(env, payload):
        # Your AI analysis logic here
        pass
"""

import logging
from functools import wraps
from collections import defaultdict

_logger = logging.getLogger(__name__)

# Global registry for event hooks - imported by event_hook_manager
_event_hooks_registry = defaultdict(list)


def event_hook(event_name, priority=10, async_execution=False):
    """
    Decorator for registering event hook handlers
    
    Args:
        event_name (str): Name of the event to listen for
        priority (int): Execution priority (lower numbers execute first)
        async_execution (bool): Whether to execute asynchronously (future feature)
    
    Usage:
        @event_hook('sale.order.created')
        def handle_order_created(env, payload):
            # Handle the event
            # env: Odoo environment object
            # payload: dict containing event data
            pass
    
    Supported Events:
        - sale.order.created: When a new sales order is created
        - sale.order.confirmed: When a sales order is confirmed
        - crm.lead.stage_changed: When a CRM lead stage changes
        - account.invoice.overdue: When an invoice becomes overdue
        - stock.picking.delivered: When a delivery is completed
        - hr.employee.created: When a new employee is created
        - project.task.completed: When a project task is completed
    """
    def decorator(func):
        # Validate function signature
        import inspect
        sig = inspect.signature(func)
        params = list(sig.parameters.keys())
        
        if len(params) < 2 or params[0] != 'env' or params[1] != 'payload':
            _logger.warning(
                f'Event hook function {func.__name__} should have signature: '
                f'func(env, payload). Current signature: {sig}'
            )
        
        # Register the handler in the global registry
        handler_info = {
            'function': func,
            'priority': priority,
            'async_execution': async_execution,
            'name': func.__name__,
            'module': func.__module__,
            'doc': func.__doc__ or 'No description provided',
        }
        _event_hooks_registry[event_name].append(handler_info)
        
        # Sort handlers by priority
        _event_hooks_registry[event_name].sort(key=lambda x: x['priority'])
        
        _logger.info(f'Registered event hook: {func.__name__} for event: {event_name} (priority: {priority})')
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            return func(*args, **kwargs)
        
        # Add metadata to the wrapper function
        wrapper._event_hook_info = handler_info
        wrapper._event_name = event_name
        
        return wrapper
    return decorator


def get_registered_hooks(event_name=None):
    """
    Get registered hooks for a specific event or all events
    
    Args:
        event_name (str, optional): Specific event name
        
    Returns:
        dict: Dictionary of event hooks
    """
    if event_name:
        return {event_name: _event_hooks_registry.get(event_name, [])}
    return dict(_event_hooks_registry)


def clear_hooks(event_name=None):
    """
    Clear registered hooks (mainly for testing)
    
    Args:
        event_name (str, optional): Specific event name to clear, or None for all
    """
    if event_name:
        if event_name in _event_hooks_registry:
            del _event_hooks_registry[event_name]
    else:
        _event_hooks_registry.clear()
    
    _logger.info(f'Cleared event hooks for: {event_name or "all events"}')


# Utility functions for common event patterns

def create_ai_analysis_hook(event_name, analysis_prompt_template, model_name=None, 
                          record_field='record_id', message_field='message'):
    """
    Factory function to create standardized AI analysis hooks
    
    Args:
        event_name (str): Event name to listen for
        analysis_prompt_template (str): Template for AI prompt with {data} placeholder
        model_name (str): Odoo model name to post messages to
        record_field (str): Field name in payload containing record ID
        message_field (str): Field name for message content
    
    Returns:
        function: Decorated event hook function
    """
    def create_handler():
        @event_hook(event_name)
        def ai_analysis_handler(env, payload):
            try:
                # Get Gemini client
                gemini_client = env['gemini.client'].get_default_client()
                
                # Prepare analysis prompt
                prompt = analysis_prompt_template.format(data=payload.get('data', {}))
                
                # Get AI analysis
                analysis = gemini_client.ask_safe(
                    prompt, 
                    context={'event': event_name, 'timestamp': payload.get('timestamp')},
                    fallback_response=f"AI analysis temporarily unavailable for {event_name}"
                )
                
                # Post message to record if model and record ID are provided
                if model_name and record_field in payload and payload[record_field]:
                    record = env[model_name].browse(payload[record_field])
                    if record.exists():
                        record.message_post(
                            body=f"<p><strong>AI Analysis:</strong></p><p>{analysis}</p>",
                            message_type='comment',
                            subtype_xmlid='mail.mt_note'
                        )
                
                return {
                    'status': 'success',
                    'analysis': analysis,
                    'model': model_name,
                    'record_id': payload.get(record_field)
                }
                
            except Exception as e:
                _logger.error(f'AI analysis hook failed for {event_name}: {str(e)}')
                return {
                    'status': 'error',
                    'error': str(e)
                }
        
        return ai_analysis_handler
    
    return create_handler()


# Pre-defined event constants for better IDE support and validation
class EventTypes:
    """Constants for supported event types"""
    
    # Sales events
    SALE_ORDER_CREATED = 'sale.order.created'
    SALE_ORDER_CONFIRMED = 'sale.order.confirmed'
    SALE_ORDER_CANCELLED = 'sale.order.cancelled'
    
    # CRM events
    CRM_LEAD_CREATED = 'crm.lead.created'
    CRM_LEAD_STAGE_CHANGED = 'crm.lead.stage_changed'
    CRM_LEAD_WON = 'crm.lead.won'
    CRM_LEAD_LOST = 'crm.lead.lost'
    
    # Accounting events
    ACCOUNT_INVOICE_CREATED = 'account.invoice.created'
    ACCOUNT_INVOICE_POSTED = 'account.invoice.posted'
    ACCOUNT_INVOICE_OVERDUE = 'account.invoice.overdue'
    ACCOUNT_PAYMENT_RECEIVED = 'account.payment.received'
    
    # Inventory events
    STOCK_PICKING_CREATED = 'stock.picking.created'
    STOCK_PICKING_DELIVERED = 'stock.picking.delivered'
    STOCK_LEVEL_LOW = 'stock.level.low'
    STOCK_MOVE_DONE = 'stock.move.done'
    
    # HR events
    HR_EMPLOYEE_CREATED = 'hr.employee.created'
    HR_EMPLOYEE_DEPARTED = 'hr.employee.departed'
    HR_LEAVE_REQUEST = 'hr.leave.request'
    
    # Project events
    PROJECT_TASK_CREATED = 'project.task.created'
    PROJECT_TASK_COMPLETED = 'project.task.completed'
    PROJECT_MILESTONE_REACHED = 'project.milestone.reached'
    
    # System events
    SYSTEM_ERROR = 'system.error'
    SYSTEM_WARNING = 'system.warning'
    AI_SERVICE_UNAVAILABLE = 'ai.service.unavailable'


# Validation helpers
def validate_event_payload(payload, required_fields=None):
    """
    Validate event payload structure
    
    Args:
        payload (dict): Event payload to validate
        required_fields (list): List of required field names
        
    Returns:
        bool: True if valid, raises exception if invalid
    """
    if not isinstance(payload, dict):
        raise ValueError('Event payload must be a dictionary')
    
    if required_fields:
        missing_fields = [field for field in required_fields if field not in payload]
        if missing_fields:
            raise ValueError(f'Missing required fields in payload: {missing_fields}')
    
    return True


def create_event_payload(model_name, record_id, data=None, user_id=None, **kwargs):
    """
    Create a standardized event payload
    
    Args:
        model_name (str): Odoo model name
        record_id (int): Record ID
        data (dict): Additional data
        user_id (int): User ID (defaults to current user)
        **kwargs: Additional payload fields
        
    Returns:
        dict: Standardized event payload
    """
    from odoo import fields
    
    payload = {
        'timestamp': fields.Datetime.now(),
        'model': model_name,
        'record_id': record_id,
        'user_id': user_id,
        'data': data or {},
    }
    
    # Add any additional fields
    payload.update(kwargs)
    
    return payload