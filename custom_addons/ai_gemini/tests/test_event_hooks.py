# -*- coding: utf-8 -*-

import logging
from odoo.tests.common import TransactionCase
from odoo.addons.ai_gemini.event_hooks import event_hook, EventTypes, create_event_payload, clear_hooks

_logger = logging.getLogger(__name__)


class TestEventHooks(TransactionCase):
    
    def setUp(self):
        super().setUp()
        # Clear any existing hooks before each test
        clear_hooks()
        
        # Ensure we have an active event hook manager
        self.hook_manager = self.env['event.hook.manager'].search([('active', '=', True)], limit=1)
        if not self.hook_manager:
            self.hook_manager = self.env['event.hook.manager'].create({
                'name': 'Test Event Hook Manager',
                'active': True,
            })
    
    def test_event_hook_registration(self):
        """Test that event hooks are properly registered"""
        
        # Define a test handler
        @event_hook('test.event.created')
        def test_handler(env, payload):
            return {'status': 'success', 'message': 'Test handler executed'}
        
        # Check that the hook was registered
        hooks = self.hook_manager.get_registered_hooks('test.event.created')
        self.assertIn('test.event.created', hooks)
        self.assertEqual(len(hooks['test.event.created']), 1)
        self.assertEqual(hooks['test.event.created'][0]['name'], 'test_handler')
    
    def test_event_hook_execution(self):
        """Test that event hooks are properly executed"""
        
        # Track execution
        execution_log = []
        
        @event_hook('test.event.execution')
        def test_execution_handler(env, payload):
            execution_log.append({
                'handler': 'test_execution_handler',
                'payload': payload,
                'env_available': env is not None
            })
            return {'status': 'success', 'data': payload.get('test_data')}
        
        # Create test payload
        payload = create_event_payload(
            model_name='res.partner',
            record_id=1,
            data={'test_data': 'test_value'},
            user_id=self.env.user.id
        )
        
        # Trigger the event
        result = self.hook_manager.trigger_event('test.event.execution', payload)
        
        # Verify execution
        self.assertEqual(result['status'], 'success')
        self.assertEqual(result['handlers_executed'], 1)
        self.assertEqual(result['successful_handlers'], 1)
        self.assertEqual(result['failed_handlers'], 0)
        
        # Verify handler was called
        self.assertEqual(len(execution_log), 1)
        self.assertTrue(execution_log[0]['env_available'])
        self.assertEqual(execution_log[0]['payload']['data']['test_data'], 'test_value')
    
    def test_multiple_handlers_priority(self):
        """Test that multiple handlers execute in priority order"""
        
        execution_order = []
        
        @event_hook('test.priority.event', priority=20)
        def low_priority_handler(env, payload):
            execution_order.append('low_priority')
            return {'status': 'success'}
        
        @event_hook('test.priority.event', priority=5)
        def high_priority_handler(env, payload):
            execution_order.append('high_priority')
            return {'status': 'success'}
        
        @event_hook('test.priority.event', priority=10)
        def medium_priority_handler(env, payload):
            execution_order.append('medium_priority')
            return {'status': 'success'}
        
        # Create test payload
        payload = create_event_payload('test.model', 1)
        
        # Trigger the event
        result = self.hook_manager.trigger_event('test.priority.event', payload)
        
        # Verify execution order (priority 5, 10, 20)
        self.assertEqual(result['handlers_executed'], 3)
        self.assertEqual(execution_order, ['high_priority', 'medium_priority', 'low_priority'])
    
    def test_handler_error_isolation(self):
        """Test that handler errors don't affect other handlers"""
        
        execution_log = []
        
        @event_hook('test.error.isolation', priority=1)
        def failing_handler(env, payload):
            execution_log.append('failing_handler')
            raise Exception('Test error')
        
        @event_hook('test.error.isolation', priority=2)
        def successful_handler(env, payload):
            execution_log.append('successful_handler')
            return {'status': 'success'}
        
        # Create test payload
        payload = create_event_payload('test.model', 1)
        
        # Trigger the event
        result = self.hook_manager.trigger_event('test.error.isolation', payload)
        
        # Verify that both handlers were called despite the error
        self.assertEqual(result['handlers_executed'], 2)
        self.assertEqual(result['successful_handlers'], 1)
        self.assertEqual(result['failed_handlers'], 1)
        self.assertEqual(result['status'], 'partial_success')
        
        # Verify execution order
        self.assertEqual(execution_log, ['failing_handler', 'successful_handler'])
    
    def test_payload_validation(self):
        """Test payload validation and sanitization"""
        
        @event_hook('test.payload.validation')
        def validation_handler(env, payload):
            return {'received_payload': payload}
        
        # Test with minimal payload
        minimal_payload = {'model': 'test.model', 'record_id': 1}
        result = self.hook_manager.trigger_event('test.payload.validation', minimal_payload)
        
        # Verify that required fields were added
        self.assertEqual(result['status'], 'success')
        
        # The payload should have been validated and enhanced
        handler_result = result['results'][0]['result']
        received_payload = handler_result['received_payload']
        
        self.assertIn('timestamp', received_payload)
        self.assertIn('user_id', received_payload)
        self.assertEqual(received_payload['model'], 'test.model')
        self.assertEqual(received_payload['record_id'], 1)
    
    def test_no_handlers_registered(self):
        """Test behavior when no handlers are registered for an event"""
        
        # Trigger an event with no registered handlers
        payload = create_event_payload('test.model', 1)
        result = self.hook_manager.trigger_event('nonexistent.event', payload)
        
        # Should succeed but execute no handlers
        self.assertEqual(result['status'], 'success')
        self.assertEqual(result['handlers_executed'], 0)
    
    def test_event_statistics(self):
        """Test event processing statistics"""
        
        @event_hook('test.statistics.event')
        def stats_handler(env, payload):
            return {'status': 'success'}
        
        # Get initial statistics
        initial_stats = self.hook_manager.get_event_statistics()
        
        # Trigger some events
        payload = create_event_payload('test.model', 1)
        self.hook_manager.trigger_event('test.statistics.event', payload)
        self.hook_manager.trigger_event('test.statistics.event', payload)
        
        # Get updated statistics
        updated_stats = self.hook_manager.get_event_statistics()
        
        # Verify statistics were updated
        self.assertEqual(updated_stats['total_events'], initial_stats['total_events'] + 2)
        self.assertEqual(updated_stats['successful_executions'], initial_stats['successful_executions'] + 2)
        self.assertIsNotNone(updated_stats['last_event_time'])
    
    def tearDown(self):
        super().tearDown()
        # Clean up hooks after each test
        clear_hooks()