# -*- coding: utf-8 -*-
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDiscountRuleAndOrder(TransactionCase):
    """Test pos.discount.rule selection, validation, and pos.order integration."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Rule = cls.env["pos.discount.rule"]
        cls.Partner = cls.env["res.partner"]
        cls.History = cls.env["pos.loyalty.history"]

        cls.silver_partner = cls.Partner.create({
            "name": "Silver Customer",
            "loyalty_points": 600,
        })

        # Deactivate any default rules for silver so test assertions are isolated
        cls.Rule.search([("loyalty_tier", "=", "silver")]).write({"active": False})

        cls.rule_low = cls.Rule.create({
            "name": "Silver 5%",
            "loyalty_tier": "silver",
            "discount_percentage": 5.0,
            "minimum_order_amount": 100.0,
            "active": True,
        })
        cls.rule_high = cls.Rule.create({
            "name": "Silver VIP 12%",
            "loyalty_tier": "silver",
            "discount_percentage": 12.0,
            "minimum_order_amount": 500.0,
            "active": True,
        })
        cls.rule_inactive = cls.Rule.create({
            "name": "Silver Inactive 50%",
            "loyalty_tier": "silver",
            "discount_percentage": 50.0,
            "minimum_order_amount": 0.0,
            "active": False,
        })

    def test_01_rule_validation_constraints(self):
        with self.assertRaises(ValidationError):
            self.Rule.create({
                "name": "Invalid > 100",
                "loyalty_tier": "bronze",
                "discount_percentage": 105.0,
            })
        with self.assertRaises(ValidationError):
            self.Rule.create({
                "name": "Invalid < 0",
                "loyalty_tier": "bronze",
                "discount_percentage": -5.0,
            })
        with self.assertRaises(ValidationError):
            self.Rule.create({
                "name": "Invalid min amount",
                "loyalty_tier": "bronze",
                "discount_percentage": 5.0,
                "minimum_order_amount": -10.0,
            })

    def test_02_rule_selection_priority_and_minimum_amount(self):
        # Below minimum (50 < 100): no rule
        none_rule = self.Rule.get_applicable_rule("silver", 50.0)
        self.assertFalse(none_rule)

        # Between 100 and 500: selects 5% rule (ignores inactive 50%)
        mid_rule = self.Rule.get_applicable_rule("silver", 300.0)
        self.assertEqual(mid_rule, self.rule_low)

        # >= 500: selects highest discount (12%)
        top_rule = self.Rule.get_applicable_rule("silver", 600.0)
        self.assertEqual(top_rule, self.rule_high)

    def test_03_pos_order_discount_and_idempotent_points(self):
        pos_config = self.env["pos.config"].search([], limit=1)
        if not pos_config:
            self.skipTest("No pos.config available in database")

        product = self.env["product.product"].search([("available_in_pos", "=", True)], limit=1)
        if not product:
            self.skipTest("No POS product available in database")

        session = pos_config.current_session_id or self.env["pos.session"].create({
            "user_id": self.env.uid,
            "config_id": pos_config.id,
        })

        order = self.env["pos.order"].create({
            "session_id": session.id,
            "partner_id": self.silver_partner.id,
            "amount_total": 1000.0,
            "amount_tax": 0.0,
            "amount_paid": 0.0,
            "amount_return": 0.0,
            "lines": [(0, 0, {
                "product_id": product.id,
                "qty": 1,
                "price_unit": 1000.0,
                "price_subtotal": 1000.0,
                "price_subtotal_incl": 1000.0,
            })],
        })

        order._apply_loyalty_discount()
        self.assertEqual(order.loyalty_rule_id, self.rule_high)
        self.assertEqual(order.loyalty_discount_percentage, 12.0)
        self.assertEqual(order.loyalty_discount_amount, 120.0)
        self.assertEqual(order.lines[0].discount, 12.0)

        # Mark paid and award points (880 // 100 = 8 points)
        order.write({"state": "paid", "amount_total": 880.0, "amount_paid": 880.0})
        order._apply_loyalty_points()
        self.assertEqual(order.loyalty_points_earned, 8)
        self.assertEqual(self.silver_partner.loyalty_points, 608)

        # Idempotency: calling again must NOT award points twice
        order._apply_loyalty_points()
        self.assertEqual(self.silver_partner.loyalty_points, 608)
        self.assertEqual(
            self.History.search_count([("pos_order_id", "=", order.id), ("transaction_type", "=", "order_earn")]),
            1,
        )
