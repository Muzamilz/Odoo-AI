# -*- coding: utf-8 -*-

import logging
import json
from odoo import models, fields, api, _
from odoo.exceptions import UserError
from ..event_hooks import create_event_payload, EventTypes

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # Add fields to track AI analysis
    ai_analysis_done = fields.Boolean('AI Analysis Done', default=False, readonly=True)
    ai_risk_level = fields.Selection([
        ('low', 'Low Risk'),
        ('medium', 'Medium Risk'),
        ('high', 'High Risk'),
    ], string='AI Risk Assessment', readonly=True)
    ai_summary = fields.Text('AI Summary', readonly=True)
    high_value_flag = fields.Boolean('High Value Order', default=False, readonly=True)

    @api.model
    def create(self, vals):
        """Override create to trigger AI analysis event"""
        # Create the order first
        order = super().create(vals)
        
        # Trigger AI analysis event
        self._trigger_order_created_event(order)
        
        return order

    def action_confirm(self):
        """Override confirm to trigger order confirmation event"""
        result = super().action_confirm()
        
        # Trigger confirmation event for each confirmed order
        for order in self:
            if order.state in ['sale', 'done']:
                self._trigger_order_confirmed_event(order)
        
        return result

    def _trigger_order_created_event(self, order):
        """Trigger the sales order created event"""
        try:
            # Prepare order data for AI analysis
            order_data = self._prepare_order_data_for_ai(order)
            
            # Create event payload
            payload = create_event_payload(
                model_name='sale.order',
                record_id=order.id,
                data=order_data,
                user_id=self.env.user.id,
                event_type='created'
            )
            
            # Trigger the event
            hook_manager = self.env['event.hook.manager'].search([('active', '=', True)], limit=1)
            if hook_manager:
                result = hook_manager.trigger_event(EventTypes.SALE_ORDER_CREATED, payload)
                _logger.info(f'Sales order created event triggered for order {order.name}: {result.get("status")}')
            else:
                _logger.warning('No active event hook manager found for sales order creation')
                
        except Exception as e:
            _logger.error(f'Failed to trigger sales order created event for {order.name}: {str(e)}')

    def _trigger_order_confirmed_event(self, order):
        """Trigger the sales order confirmed event"""
        try:
            # Prepare order data
            order_data = self._prepare_order_data_for_ai(order)
            order_data.update({
                'confirmation_date': order.date_order,
                'delivery_date': order.commitment_date,
                'payment_term': order.payment_term_id.name if order.payment_term_id else None,
            })
            
            # Create event payload
            payload = create_event_payload(
                model_name='sale.order',
                record_id=order.id,
                data=order_data,
                user_id=self.env.user.id,
                event_type='confirmed'
            )
            
            # Trigger the event
            hook_manager = self.env['event.hook.manager'].search([('active', '=', True)], limit=1)
            if hook_manager:
                result = hook_manager.trigger_event(EventTypes.SALE_ORDER_CONFIRMED, payload)
                _logger.info(f'Sales order confirmed event triggered for order {order.name}: {result.get("status")}')
                
        except Exception as e:
            _logger.error(f'Failed to trigger sales order confirmed event for {order.name}: {str(e)}')

    def _prepare_order_data_for_ai(self, order):
        """Prepare comprehensive order data for AI analysis"""
        # Customer information
        customer = order.partner_id
        customer_data = {
            'name': customer.name,
            'is_company': customer.is_company,
            'country': customer.country_id.name if customer.country_id else None,
            'industry': customer.industry_id.name if customer.industry_id else None,
            'credit_limit': customer.credit_limit,
            'total_receivable': customer.credit,
            'payment_terms': customer.property_payment_term_id.name if customer.property_payment_term_id else None,
        }
        
        # Order financial information
        financial_data = {
            'amount_untaxed': order.amount_untaxed,
            'amount_tax': order.amount_tax,
            'amount_total': order.amount_total,
            'currency': order.currency_id.name,
            'payment_term': order.payment_term_id.name if order.payment_term_id else None,
        }
        
        # Order lines information
        order_lines = []
        for line in order.order_line:
            if line.product_id:  # Skip non-product lines
                line_data = {
                    'product_name': line.product_id.name,
                    'product_category': line.product_id.categ_id.name if line.product_id.categ_id else None,
                    'quantity': line.product_uom_qty,
                    'unit_price': line.price_unit,
                    'subtotal': line.price_subtotal,
                    'discount': line.discount,
                }
                order_lines.append(line_data)
        
        # Sales information
        sales_data = {
            'salesperson': order.user_id.name if order.user_id else None,
            'sales_team': order.team_id.name if order.team_id else None,
            'source': order.source_id.name if order.source_id else None,
            'campaign': order.campaign_id.name if order.campaign_id else None,
        }
        
        # Delivery information
        delivery_data = {
            'delivery_address': order.partner_shipping_id.name if order.partner_shipping_id else customer.name,
            'delivery_country': order.partner_shipping_id.country_id.name if order.partner_shipping_id and order.partner_shipping_id.country_id else None,
            'requested_date': order.commitment_date,
            'warehouse': order.warehouse_id.name if order.warehouse_id else None,
        }
        
        return {
            'order_name': order.name,
            'order_date': order.date_order,
            'state': order.state,
            'customer': customer_data,
            'financial': financial_data,
            'order_lines': order_lines,
            'sales': sales_data,
            'delivery': delivery_data,
            'line_count': len(order_lines),
            'note': order.note or '',
        }

    def action_trigger_ai_analysis(self):
        """Manual action to trigger AI analysis"""
        self.ensure_one()
        
        try:
            # Prepare order data
            order_data = self._prepare_order_data_for_ai(self)
            
            # Get Gemini client
            gemini_client = self.env['gemini.client'].get_default_client()
            
            # Create comprehensive analysis prompt
            prompt = self._create_analysis_prompt(order_data)
            
            # Get AI analysis
            analysis = gemini_client.ask(
                prompt,
                context={
                    'order_id': self.id,
                    'customer_id': self.partner_id.id,
                    'event': 'manual_analysis'
                }
            )
            
            # Parse and store analysis results
            self._process_ai_analysis_result(analysis)
            
            # Post analysis to order
            self.message_post(
                body=f"""
                <div class='alert alert-info'>
                    <h4>🤖 AI Order Analysis (Manual)</h4>
                    <p>{analysis}</p>
                </div>
                """,
                message_type='comment',
                subtype_xmlid='mail.mt_note'
            )
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('AI Analysis Complete'),
                    'message': _('AI analysis has been completed and posted to the order.'),
                    'type': 'success',
                }
            }
            
        except Exception as e:
            _logger.error(f'Manual AI analysis failed for order {self.name}: {str(e)}')
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Analysis Failed'),
                    'message': _('AI analysis failed: %s') % str(e),
                    'type': 'danger',
                }
            }

    def _create_analysis_prompt(self, order_data):
        """Create a comprehensive analysis prompt for the AI"""
        prompt = f"""
        Analyze this sales order and provide comprehensive insights:

        ORDER DETAILS:
        - Order: {order_data['order_name']}
        - Date: {order_data['order_date']}
        - Total Amount: {order_data['financial']['amount_total']} {order_data['financial']['currency']}
        - Number of Items: {order_data['line_count']}

        CUSTOMER INFORMATION:
        - Customer: {order_data['customer']['name']}
        - Type: {'Company' if order_data['customer']['is_company'] else 'Individual'}
        - Country: {order_data['customer']['country'] or 'Not specified'}
        - Industry: {order_data['customer']['industry'] or 'Not specified'}
        - Credit Limit: {order_data['customer']['credit_limit']}
        - Outstanding Receivables: {order_data['customer']['total_receivable']}

        SALES INFORMATION:
        - Salesperson: {order_data['sales']['salesperson'] or 'Not assigned'}
        - Sales Team: {order_data['sales']['sales_team'] or 'Not specified'}
        - Source: {order_data['sales']['source'] or 'Not specified'}

        ORDER LINES:
        """
        
        # Add order lines details
        for i, line in enumerate(order_data['order_lines'][:5], 1):  # Limit to first 5 lines
            prompt += f"""
        {i}. {line['product_name']} - Qty: {line['quantity']}, Price: {line['unit_price']}, Subtotal: {line['subtotal']}"""
        
        if len(order_data['order_lines']) > 5:
            prompt += f"\n        ... and {len(order_data['order_lines']) - 5} more items"
        
        prompt += f"""

        DELIVERY:
        - Delivery Address: {order_data['delivery']['delivery_address']}
        - Requested Date: {order_data['delivery']['requested_date'] or 'Not specified'}

        Please provide a comprehensive analysis including:

        1. RISK ASSESSMENT (Low/Medium/High):
           - Credit risk based on customer financials
           - Delivery risk factors
           - Payment risk assessment

        2. ORDER INSIGHTS:
           - Order value assessment (is this typical for this customer?)
           - Product mix analysis
           - Pricing observations

        3. CUSTOMER ANALYSIS:
           - Customer relationship status
           - Growth potential
           - Any red flags or opportunities

        4. RECOMMENDATIONS:
           - Immediate actions needed
           - Follow-up suggestions
           - Risk mitigation steps

        5. PRIORITY LEVEL:
           - Should this order receive special attention?
           - Timeline for follow-up actions

        Keep the analysis practical, actionable, and focused on business value.
        """
        
        return prompt

    def _process_ai_analysis_result(self, analysis):
        """Process AI analysis result and extract structured data"""
        try:
            # Simple keyword-based risk assessment
            analysis_lower = analysis.lower()
            
            # Determine risk level based on keywords
            if any(keyword in analysis_lower for keyword in ['high risk', 'significant risk', 'major concern', 'urgent']):
                risk_level = 'high'
            elif any(keyword in analysis_lower for keyword in ['medium risk', 'moderate risk', 'some concern', 'caution']):
                risk_level = 'medium'
            else:
                risk_level = 'low'
            
            # Check for high-value flag
            high_value = self.amount_total > 10000  # Configurable threshold
            
            # Update order fields
            self.write({
                'ai_analysis_done': True,
                'ai_risk_level': risk_level,
                'ai_summary': analysis[:500] + '...' if len(analysis) > 500 else analysis,
                'high_value_flag': high_value,
            })
            
            # Create activity for high-risk orders
            if risk_level == 'high':
                self.env['mail.activity'].create({
                    'activity_type_id': self.env.ref('mail.mail_activity_data_call').id,
                    'summary': f'High-risk order requires attention: {self.name}',
                    'note': f'AI analysis flagged this order as high-risk. Please review immediately.\n\nAI Summary: {analysis[:200]}...',
                    'res_id': self.id,
                    'res_model_id': self.env.ref('sale.model_sale_order').id,
                    'user_id': self.user_id.id if self.user_id else self.env.user.id,
                })
            
        except Exception as e:
            _logger.error(f'Failed to process AI analysis result for order {self.name}: {str(e)}')

    def action_view_ai_insights(self):
        """Action to view AI insights for this order"""
        self.ensure_one()
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('AI Insights for %s') % self.name,
            'res_model': 'ai.insight',
            'view_mode': 'tree,form',
            'domain': [
                ('res_model', '=', 'sale.order'),
                ('res_id', '=', self.id)
            ],
            'context': {
                'default_res_model': 'sale.order',
                'default_res_id': self.id,
            }
        }