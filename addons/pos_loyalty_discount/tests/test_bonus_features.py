# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestBonusFeatures(TransactionCase):
    """Test Loyalty Dashboard aggregation and Platinum KDS VIP notification."""

    def test_01_loyalty_dashboard_stats(self):
        self.env["res.partner"].create({
            "name": "Dashboard Platinum VIP",
            "loyalty_points": 6000,
        })
        stats = self.env["res.partner"].get_loyalty_dashboard_stats()
        self.assertGreaterEqual(stats["tier_counts"]["platinum"], 1)
        self.assertGreaterEqual(stats["total_points"], 6000)
        self.assertTrue(len(stats["top_customers"]) >= 1)

    def test_02_platinum_kds_flag_and_notification(self):
        pos_config = self.env["pos.config"].search([], limit=1)
        if not pos_config:
            self.skipTest("No pos.config available")

        session = pos_config.current_session_id or self.env["pos.session"].create({
            "user_id": self.env.uid,
            "config_id": pos_config.id,
        })
        vip_partner = self.env["res.partner"].create({
            "name": "Platinum KDS Customer",
            "loyalty_points": 5500,
        })
        order = self.env["pos.order"].create({
            "session_id": session.id,
            "partner_id": vip_partner.id,
            "amount_total": 1000.0,
            "amount_tax": 0.0,
            "amount_paid": 1000.0,
            "amount_return": 0.0,
        })
        order._notify_platinum_kds()
        self.assertTrue(order.is_platinum_vip)
