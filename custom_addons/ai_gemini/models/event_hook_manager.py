# -*- coding: utf-8 -*-

import logging
import json
import traceback
import time
from functools import wraps
from collections import defaultdict
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

# Import the global registry from event_hooks module
from ..event_hooks import _event_hooks_registry

_logger = logging.getLogger(__name__)



class EventHookManager(models.Model):
    _name = 'event.hook.manager'
    _description = 'Event Hook Manager'
    _rec_name = 'name'

    name = fields.Char('Manager Name', default='Event Hook Manager', required=True)
    active = fields.Boolean('Active', default=True)
    total_events_processed = fields.Integer('Total Events Processed', default=0, readonly=True)
    successful_executions = fields.Integer('Successful Executions', default=0, readonly=True)
    failed_executions = fields.Integer('Failed Executions', default=0, readonly=True)
    last_event_time = fields.Datetime('Last Event Time', readonly=True)

    @api.model
    def get_registered_hooks(self, event_name=None):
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

    @api.model
    def register_hook(self, event_name, handler_function, priority=10, async_execution=False):
        """
        Programmatically register an event hook handler
        
        Args:
            event_name (str): Name of the event to listen for
            handler_function (callable): Function to execute when event is triggered
            priority (int): Execution priority (lower numbers execute first)
            async_execution (bool): Whether to execute asynchronously
        """
        if not callable(handler_function):
            raise ValidationError(_('Handler function must be callable'))
        
        handler_info = {
            'function': handler_function,
            'priority': priority,
            'async_execution': async_execution,
            'name': getattr(handler_function, '__name__', 'anonymous'),
            'module': getattr(handler_function, '__module__', 'unknown'),
        }
        
        _event_hooks_registry[event_name].append(handler_info)
        
        # Sort handlers by priority
        _event_hooks_registry[event_name].sort(key=lambda x: x['priority'])
        
        _logger.info(f'Programmatically registered hook: {handler_info["name"]} for event: {event_name}')

    @api.model
    def unregister_hook(self, event_name, handler_function):
        """
        Unregister an event hook handler
        
        Args:
            event_name (str): Name of the event
            handler_function (callable): Function to unregister
        """
        if event_name in _event_hooks_registry:
            _event_hooks_registry[event_name] = [
                h for h in _event_hooks_registry[event_name] 
                if h['function'] != handler_function
            ]
            _logger.info(f'Unregistered hook for event: {event_name}')

    def _validate_payload(self, event_name, payload):
        """
        Validate event payload structure and content
        
        Args:
            event_name (str): Name of the event
            payload (dict): Event payload data
            
        Returns:
            dict: Validated and sanitized payload
        """
        if not isinstance(payload, dict):
            raise ValidationError(_('Event payload must be a dictionary'))
        
        # Basic payload structure validation
        required_fields = ['timestamp', 'user_id', 'model', 'record_id']
        for field in required_fields:
            if field not in payload:
                payload[field] = None
        
        # Set timestamp if not provided
        if not payload['timestamp']:
            payload['timestamp'] = fields.Datetime.now()
        
        # Set user_id if not provided
        if not payload['user_id']:
            payload['user_id'] = self.env.user.id
        
        # Validate data size (prevent memory issues)
        payload_str = json.dumps(payload, default=str)
        if len(payload_str) > 100000:  # 100KB limit
            _logger.warning(f'Large payload detected for event {event_name}: {len(payload_str)} bytes')
            # Truncate large data fields
            if 'data' in payload and isinstance(payload['data'], dict):
                for key, value in payload['data'].items():
                    if isinstance(value, str) and len(value) > 10000:
                        payload['data'][key] = value[:10000] + '... [truncated]'
        
        return payload

    def _execute_handler_safely(self, handler_info, event_name, payload):
        """
        Execute a single handler with error isolation
        
        Args:
            handler_info (dict): Handler information
            event_name (str): Name of the event
            payload (dict): Event payload
            
        Returns:
            dict: Execution result with status and details
        """
        start_time = time.time()
        result = {
            'handler_name': handler_info['name'],
            'status': 'success',
            'execution_time': 0,
            'error_message': None,
            'result': None
        }
        
        try:
            _logger.debug(f'Executing handler {handler_info["name"]} for event {event_name}')
            
            # Execute the handler function
            handler_result = handler_info['function'](self.env, payload)
            
            result['result'] = handler_result
            result['execution_time'] = time.time() - start_time
            
            _logger.debug(f'Handler {handler_info["name"]} executed successfully in {result["execution_time"]:.3f}s')
            
        except Exception as e:
            result['status'] = 'error'
            result['execution_time'] = time.time() - start_time
            result['error_message'] = str(e)
            
            # Log the error with full traceback
            error_details = {
                'event_name': event_name,
                'handler_name': handler_info['name'],
                'handler_module': handler_info['module'],
                'error': str(e),
                'traceback': traceback.format_exc(),
                'payload_summary': {k: str(v)[:100] for k, v in payload.items() if k != 'data'}
            }
            
            _logger.error(f'Handler execution failed: {json.dumps(error_details, indent=2)}')
            
            # Create error log entry
            try:
                self.env['ai.event.log'].sudo().create({
                    'event_name': f'{event_name}.handler_error',
                    'event_data': json.dumps(error_details),
                    'status': 'error',
                    'error_message': str(e),
                    'processing_time': result['execution_time'],
                })
            except Exception as log_error:
                _logger.error(f'Failed to log handler error: {str(log_error)}')
        
        return result

    @api.model
    def trigger_event(self, event_name, payload, synchronous=True):
        """
        Trigger an event and execute all registered handlers
        
        Args:
            event_name (str): Name of the event to trigger
            payload (dict): Event data payload
            synchronous (bool): Whether to execute handlers synchronously
            
        Returns:
            dict: Execution summary with results from all handlers
        """
        if not self.env['event.hook.manager'].search([('active', '=', True)]):
            _logger.debug('Event hook manager is disabled, skipping event processing')
            return {'status': 'disabled', 'handlers_executed': 0}
        
        start_time = time.time()
        
        try:
            # Validate and sanitize payload
            validated_payload = self._validate_payload(event_name, payload)
            
            # Get registered handlers for this event
            handlers = _event_hooks_registry.get(event_name, [])
            
            if not handlers:
                _logger.debug(f'No handlers registered for event: {event_name}')
                return {
                    'status': 'success',
                    'event_name': event_name,
                    'handlers_executed': 0,
                    'total_execution_time': time.time() - start_time,
                    'results': []
                }
            
            _logger.info(f'Triggering event {event_name} with {len(handlers)} handlers')
            
            # Execute handlers
            execution_results = []
            successful_count = 0
            failed_count = 0
            
            for handler_info in handlers:
                try:
                    # Check if handler should be executed asynchronously
                    if not synchronous and handler_info.get('async_execution', False):
                        # For now, we'll execute synchronously but log that it should be async
                        _logger.info(f'Handler {handler_info["name"]} marked for async execution (executing sync for now)')
                    
                    # Execute the handler
                    handler_result = self._execute_handler_safely(handler_info, event_name, validated_payload)
                    execution_results.append(handler_result)
                    
                    if handler_result['status'] == 'success':
                        successful_count += 1
                    else:
                        failed_count += 1
                        
                except Exception as e:
                    _logger.error(f'Critical error executing handler {handler_info.get("name", "unknown")}: {str(e)}')
                    execution_results.append({
                        'handler_name': handler_info.get('name', 'unknown'),
                        'status': 'critical_error',
                        'error_message': str(e),
                        'execution_time': 0
                    })
                    failed_count += 1
            
            # Update statistics
            manager = self.search([('active', '=', True)], limit=1)
            if manager:
                manager.sudo().write({
                    'total_events_processed': manager.total_events_processed + 1,
                    'successful_executions': manager.successful_executions + successful_count,
                    'failed_executions': manager.failed_executions + failed_count,
                    'last_event_time': fields.Datetime.now(),
                })
            
            # Log the event execution
            total_execution_time = time.time() - start_time
            
            try:
                self.env['ai.event.log'].sudo().create({
                    'event_name': event_name,
                    'event_data': json.dumps({
                        'payload_summary': {k: str(v)[:200] for k, v in validated_payload.items() if k != 'data'},
                        'handlers_count': len(handlers),
                        'successful_handlers': successful_count,
                        'failed_handlers': failed_count,
                    }),
                    'status': 'success' if failed_count == 0 else 'partial_success' if successful_count > 0 else 'error',
                    'processing_time': total_execution_time,
                    'ai_response': f'Executed {successful_count}/{len(handlers)} handlers successfully',
                })
            except Exception as log_error:
                _logger.error(f'Failed to log event execution: {str(log_error)}')
            
            result = {
                'status': 'success' if failed_count == 0 else 'partial_success' if successful_count > 0 else 'error',
                'event_name': event_name,
                'handlers_executed': len(handlers),
                'successful_handlers': successful_count,
                'failed_handlers': failed_count,
                'total_execution_time': total_execution_time,
                'results': execution_results
            }
            
            _logger.info(f'Event {event_name} processing completed: {successful_count}/{len(handlers)} handlers successful in {total_execution_time:.3f}s')
            
            return result
            
        except Exception as e:
            _logger.error(f'Critical error in event processing for {event_name}: {str(e)}')
            _logger.error(traceback.format_exc())
            
            # Try to log the critical error
            try:
                self.env['ai.event.log'].sudo().create({
                    'event_name': f'{event_name}.critical_error',
                    'event_data': json.dumps({'error': str(e), 'traceback': traceback.format_exc()}),
                    'status': 'error',
                    'error_message': str(e),
                    'processing_time': time.time() - start_time,
                })
            except Exception:
                pass  # If we can't log, just continue
            
            return {
                'status': 'critical_error',
                'event_name': event_name,
                'error_message': str(e),
                'handlers_executed': 0,
                'total_execution_time': time.time() - start_time
            }

    @api.model
    def get_event_statistics(self):
        """Get statistics about event processing"""
        manager = self.search([('active', '=', True)], limit=1)
        if not manager:
            return {
                'total_events': 0,
                'successful_executions': 0,
                'failed_executions': 0,
                'success_rate': 0,
                'last_event_time': None,
                'registered_events': list(_event_hooks_registry.keys()),
                'total_handlers': sum(len(handlers) for handlers in _event_hooks_registry.values())
            }
        
        total_executions = manager.successful_executions + manager.failed_executions
        success_rate = (manager.successful_executions / total_executions * 100) if total_executions > 0 else 0
        
        return {
            'total_events': manager.total_events_processed,
            'successful_executions': manager.successful_executions,
            'failed_executions': manager.failed_executions,
            'success_rate': round(success_rate, 2),
            'last_event_time': manager.last_event_time,
            'registered_events': list(_event_hooks_registry.keys()),
            'total_handlers': sum(len(handlers) for handlers in _event_hooks_registry.values())
        }

    def action_reset_statistics(self):
        """Reset event processing statistics"""
        self.ensure_one()
        self.write({
            'total_events_processed': 0,
            'successful_executions': 0,
            'failed_executions': 0,
            'last_event_time': False,
        })
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Event hook statistics have been reset.'),
                'type': 'success',
            }
        }

    def action_view_event_logs(self):
        """View event logs related to this manager"""
        return {
            'type': 'ir.actions.act_window',
            'name': _('Event Logs'),
            'res_model': 'ai.event.log',
            'view_mode': 'tree,form',
            'domain': [],
            'context': {'default_event_name': 'event_hook'},
        }