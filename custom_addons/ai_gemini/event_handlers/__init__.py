# -*- coding: utf-8 -*-

"""
Event Hook Handlers

This package contains all event hook handlers for the AI Gemini integration.
Handlers are automatically registered when the module is loaded.
"""

# Import all handler modules to register the event hooks
from . import sale_order_handlers
from . import crm_lead_handlers
from . import business_event_handlers