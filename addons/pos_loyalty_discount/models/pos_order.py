# -*- coding: utf-8 -*-
import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

POINTS_PER_ETB_UNIT = 100  # 1 loyalty point per 100 ETB spent


class PosOrder(models.Model):
    """Extend pos.order with authoritative loyalty discount and point awards."""

    _inherit = "pos.order"

    loyalty_rule_id = fields.Many2one(
        comodel_name="pos.discount.rule",
        string="Applied Loyalty Rule",
        readonly=True,
    )
    loyalty_discount_percentage = fields.Float(
        string="Loyalty Discount (%)",
        readonly=True,
        default=0.0,
    )
    loyalty_discount_amount = fields.Float(
        string="Loyalty Discount Amount",
        readonly=True,
        default=0.0,
    )
    loyalty_points_earned = fields.Integer(
        string="Loyalty Points Earned",
        readonly=True,
        default=0,
    )
    is_platinum_vip = fields.Boolean(
        string="Platinum VIP Order",
        readonly=True,
        default=False,
    )

    @api.model
    def _order_fields(self, ui_order):
        res = super()._order_fields(ui_order)
        res.update({
            "loyalty_rule_id": ui_order.get("loyalty_rule_id") or False,
            "loyalty_discount_percentage": ui_order.get("loyalty_discount_percentage", 0.0),
            "loyalty_discount_amount": ui_order.get("loyalty_discount_amount", 0.0),
        })
        return res

    def _apply_loyalty_discount(self):
        """Select and record the authoritative loyalty discount for each eligible order.

        Prevents double-discounting: if lines already carry a discount (e.g. from the POS UI),
        we record the matching rule/percentage without stacking another line discount.
        """
        Rule = self.env["pos.discount.rule"]
        for order in self:
            if not order.partner_id or order.amount_total <= 0 or order.refunded_order_ids:
                continue

            base_amount = sum(line.qty * line.price_unit for line in order.lines) or order.amount_total
            rule = Rule.get_applicable_rule(
                tier=order.partner_id.loyalty_tier,
                order_amount=base_amount,
                company_id=order.company_id.id,
            )
            if not rule:
                continue

            has_existing_line_discount = any(line.discount > 0 for line in order.lines)
            if not has_existing_line_discount and rule.discount_percentage > 0:
                order.lines.write({"discount": rule.discount_percentage})
                order._onchange_amount_all()

            discount_amount = Rule.compute_discount_amount(base_amount, rule.discount_percentage)
            order.write({
                "loyalty_rule_id": rule.id,
                "loyalty_discount_percentage": rule.discount_percentage,
                "loyalty_discount_amount": discount_amount,
            })

    def _apply_loyalty_points(self):
        """Award or deduct loyalty points idempotently when an order is paid."""
        History = self.env["pos.loyalty.history"]
        for order in self:
            if not order.partner_id or order.state not in ("paid", "done", "invoiced"):
                continue

            is_refund = order.amount_total < 0 or bool(order.refunded_order_ids)
            tx_type = "order_refund" if is_refund else "order_earn"

            already_recorded = History.search_count([
                ("pos_order_id", "=", order.id),
                ("transaction_type", "=", tx_type),
            ])
            if already_recorded:
                _logger.info(
                    "Skipping duplicate loyalty %s for POS order %s (id=%s)",
                    tx_type, order.name, order.id,
                )
                continue

            raw_points = int(abs(order.amount_total) // POINTS_PER_ETB_UNIT)
            if raw_points <= 0:
                continue

            partner = order.partner_id
            requested_delta = -raw_points if is_refund else raw_points
            applied_delta = partner._adjust_loyalty_points(requested_delta)
            if applied_delta == 0:
                continue

            History.create({
                "partner_id": partner.id,
                "pos_order_id": order.id,
                "points": applied_delta,
                "transaction_type": tx_type,
                "note": f"POS Order {order.name}",
                "company_id": order.company_id.id,
            })
            order.loyalty_points_earned = applied_delta

    def _notify_platinum_kds(self):
        """Broadcast a real-time bus notification when a Platinum customer places an order."""
        for order in self:
            if order.partner_id and order.partner_id.loyalty_tier == "platinum" and not order.is_platinum_vip:
                order.is_platinum_vip = True
                payload = {
                    "order_id": order.id,
                    "order_name": order.name,
                    "partner_name": order.partner_id.name,
                    "amount_total": order.amount_total,
                }
                self.env["bus.bus"]._sendone(
                    self.env.user.partner_id,
                    "pos_loyalty_discount/kds_platinum",
                    payload,
                )
                _logger.info(
                    "KDS Platinum VIP alert sent for order %s (customer=%s)",
                    order.name,
                    order.partner_id.name,
                )

    @api.model
    def _process_order(self, order, draft, existing_order):
        order_id = super()._process_order(order, draft, existing_order)
        pos_order = self.browse(order_id)
        if not draft:
            pos_order._apply_loyalty_discount()
            pos_order._apply_loyalty_points()
            pos_order._notify_platinum_kds()
        return order_id

    def action_pos_order_paid(self):
        res = super().action_pos_order_paid()
        self._apply_loyalty_points()
        return res
