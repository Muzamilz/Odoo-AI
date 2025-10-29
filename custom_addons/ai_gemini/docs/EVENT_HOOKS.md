# Event Hook System Documentation

## Overview

The Event Hook System is a powerful framework that enables AI-driven automation in response to business events within the Odoo ERP system. It allows developers to easily register handlers that respond to specific business events with intelligent AI-powered actions.

## Key Features

- **Decorator-based Registration**: Simple `@event_hook` decorator for registering handlers
- **Priority-based Execution**: Control execution order with priority levels
- **Error Isolation**: Failed handlers don't affect other handlers
- **Comprehensive Logging**: Full audit trail of all event processing
- **Payload Validation**: Automatic validation and sanitization of event data
- **Statistics Tracking**: Monitor system performance and success rates

## Quick Start

### 1. Basic Event Hook

```python
from odoo.addons.ai_gemini.event_hooks import event_hook

@event_hook('sale.order.created')
def analyze_new_order(env, payload):
    """Analyze new sales orders with AI"""
    order_id = payload.get('record_id')
    order = env['sale.order'].browse(order_id)
    
    # Get AI analysis
    gemini_client = env['gemini.client'].get_default_client()
    analysis = gemini_client.ask(f"Analyze this order: {order.name}")
    
    # Post analysis to order
    order.message_post(body=f"AI Analysis: {analysis}")
    
    return {'status': 'success', 'analysis': analysis}
```

### 2. Triggering Events

```python
from odoo.addons.ai_gemini.event_hooks import create_event_payload

# Create event payload
payload = create_event_payload(
    model_name='sale.order',
    record_id=order.id,
    data={'order_amount': order.amount_total}
)

# Trigger the event
hook_manager = env['event.hook.manager'].get_default_manager()
result = hook_manager.trigger_event('sale.order.created', payload)
```

## Supported Event Types

The system supports the following predefined event types (available in `EventTypes` class):

### Sales Events
- `sale.order.created` - New sales order created
- `sale.order.confirmed` - Sales order confirmed
- `sale.order.cancelled` - Sales order cancelled

### CRM Events
- `crm.lead.created` - New lead created
- `crm.lead.stage_changed` - Lead stage changed
- `crm.lead.won` - Lead marked as won
- `crm.lead.lost` - Lead marked as lost

### Accounting Events
- `account.invoice.created` - New invoice created
- `account.invoice.posted` - Invoice posted
- `account.invoice.overdue` - Invoice becomes overdue
- `account.payment.received` - Payment received

### Inventory Events
- `stock.picking.created` - New picking created
- `stock.picking.delivered` - Delivery completed
- `stock.level.low` - Stock level below threshold
- `stock.move.done` - Stock move completed

### HR Events
- `hr.employee.created` - New employee created
- `hr.employee.departed` - Employee departure
- `hr.leave.request` - Leave request submitted

### Project Events
- `project.task.created` - New task created
- `project.task.completed` - Task completed
- `project.milestone.reached` - Project milestone reached

## Advanced Usage

### Priority and Execution Order

```python
@event_hook('sale.order.created', priority=5)  # High priority
def urgent_order_check(env, payload):
    # This runs first
    pass

@event_hook('sale.order.created', priority=10)  # Normal priority
def standard_analysis(env, payload):
    # This runs second
    pass

@event_hook('sale.order.created', priority=20)  # Low priority
def detailed_reporting(env, payload):
    # This runs last
    pass
```

### Error Handling

```python
@event_hook('crm.lead.stage_changed')
def safe_lead_analysis(env, payload):
    try:
        # Your analysis logic here
        return {'status': 'success'}
    except Exception as e:
        # Errors are automatically logged and isolated
        return {'status': 'error', 'message': str(e)}
```

### Using AI Analysis Helper

```python
from odoo.addons.ai_gemini.event_hooks import create_ai_analysis_hook

# Create a standardized AI analysis hook
analyze_orders = create_ai_analysis_hook(
    event_name='sale.order.created',
    analysis_prompt_template='Analyze this sales order: {data}',
    model_name='sale.order',
    record_field='record_id'
)
```

## Event Payload Structure

All events receive a standardized payload with the following structure:

```python
{
    'timestamp': '2024-01-01 12:00:00',  # Event timestamp
    'model': 'sale.order',               # Odoo model name
    'record_id': 123,                    # Record ID
    'user_id': 1,                        # User who triggered the event
    'data': {                            # Additional event-specific data
        'previous_stage': 'draft',
        'new_stage': 'confirmed',
        # ... other relevant data
    }
}
```

## Configuration and Management

### Event Hook Manager

The Event Hook Manager provides centralized control and monitoring:

```python
# Get the manager
manager = env['event.hook.manager'].search([('active', '=', True)], limit=1)

# Get statistics
stats = manager.get_event_statistics()
print(f"Total events processed: {stats['total_events']}")
print(f"Success rate: {stats['success_rate']}%")

# View registered hooks
hooks = manager.get_registered_hooks()
for event_name, handlers in hooks.items():
    print(f"Event: {event_name}, Handlers: {len(handlers)}")
```

### Enabling/Disabling the System

```python
# Disable event processing
manager.active = False

# Re-enable event processing
manager.active = True
```

## Best Practices

### 1. Handler Design

- Keep handlers focused on a single responsibility
- Use descriptive function names and docstrings
- Return structured results with status information
- Handle errors gracefully and return meaningful error messages

### 2. Performance Considerations

- Avoid long-running operations in handlers
- Use `ask_safe()` method for AI calls to handle failures gracefully
- Consider using priority levels to optimize execution order
- Monitor handler execution times through event logs

### 3. AI Integration

- Always provide fallback responses for AI failures
- Include relevant context in AI prompts
- Validate AI responses before using them
- Log AI interactions for audit purposes

### 4. Testing

- Use the test utilities to verify handler behavior
- Test error scenarios and edge cases
- Verify that handlers don't interfere with each other
- Monitor system performance under load

## Monitoring and Debugging

### Event Logs

All event processing is logged in the `ai.event.log` model:

```python
# View recent event logs
logs = env['ai.event.log'].search([
    ('event_name', 'like', 'sale.order%')
], order='create_date desc', limit=10)

for log in logs:
    print(f"Event: {log.event_name}, Status: {log.status}")
```

### Statistics Dashboard

Access event processing statistics through:
- Odoo menu: AI Gemini > Event Hook Manager
- Programmatically: `manager.get_event_statistics()`

### Debugging Failed Handlers

```python
# Find failed executions
failed_logs = env['ai.event.log'].search([
    ('status', '=', 'error'),
    ('create_date', '>=', '2024-01-01')
])

for log in failed_logs:
    print(f"Failed: {log.event_name} - {log.error_message}")
```

## Integration with Odoo Models

### Automatic Event Triggering

To automatically trigger events when Odoo records are created or modified, override the relevant model methods:

```python
class SaleOrder(models.Model):
    _inherit = 'sale.order'
    
    @api.model
    def create(self, vals):
        # Create the record first
        order = super().create(vals)
        
        # Trigger the event
        payload = create_event_payload(
            model_name='sale.order',
            record_id=order.id,
            data={'order_amount': order.amount_total}
        )
        
        self.env['event.hook.manager'].trigger_event(
            'sale.order.created', 
            payload
        )
        
        return order
```

## Troubleshooting

### Common Issues

1. **No handlers executed**: Check if Event Hook Manager is active
2. **Handler errors**: Check event logs for detailed error messages
3. **Performance issues**: Monitor handler execution times and optimize slow handlers
4. **AI failures**: Ensure Gemini client is properly configured and API key is valid

### Debug Mode

Enable debug logging to see detailed event processing information:

```python
import logging
logging.getLogger('odoo.addons.ai_gemini').setLevel(logging.DEBUG)
```

## Examples

See the `examples/event_hook_examples.py` file for complete working examples of:
- Sales order analysis
- CRM lead progression tracking
- Overdue invoice management
- Project task completion analysis

## API Reference

### Decorators

- `@event_hook(event_name, priority=10, async_execution=False)`

### Utility Functions

- `create_event_payload(model_name, record_id, data=None, **kwargs)`
- `create_ai_analysis_hook(event_name, prompt_template, model_name, record_field)`
- `get_registered_hooks(event_name=None)`
- `clear_hooks(event_name=None)`

### Models

- `event.hook.manager` - Central management and execution
- `ai.event.log` - Event processing logs and audit trail

For more detailed API documentation, see the inline docstrings in the source code.