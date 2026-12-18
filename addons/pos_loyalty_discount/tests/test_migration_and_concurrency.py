# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestMigrationAndConcurrency(TransactionCase):
    """Test historical migration idempotency, dry-run, and refund clamping."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Partner = cls.env["res.partner"]
        cls.PosOrder = cls.env["pos.order"]
        cls.History = cls.env["pos.loyalty.history"]

    def test_01_historical_migration_dry_run_and_idempotency(self):
        pos_config = self.env["pos.config"].search([], limit=1)
        if not pos_config:
            self.skipTest("No pos.config available")

        session = pos_config.current_session_id or self.env["pos.session"].create({
            "user_id": self.env.uid,
            "config_id": pos_config.id,
        })
        partner = self.Partner.create({"name": "Historical Customer", "loyalty_points": 0})

        paid_order = self.PosOrder.create({
            "session_id": session.id,
            "partner_id": partner.id,
            "state": "done",
            "amount_total": 5500.0,
            "amount_tax": 0.0,
            "amount_paid": 5500.0,
            "amount_return": 0.0,
        })
        draft_order = self.PosOrder.create({
            "session_id": session.id,
            "partner_id": partner.id,
            "state": "draft",
            "amount_total": 1000.0,
            "amount_tax": 0.0,
            "amount_paid": 0.0,
            "amount_return": 0.0,
        })

        # Dry run must not mutate partner points
        dry_summary = self.Partner.run_historical_loyalty_migration(dry_run=True)
        self.assertTrue(dry_summary["dry_run"])
        self.assertGreaterEqual(dry_summary["total_points_awarded"], 55)
        self.assertEqual(partner.loyalty_points, 0)

        # Live migration awards 55 points (ignores draft_order)
        self.Partner.run_historical_loyalty_migration(dry_run=False)
        self.assertEqual(partner.loyalty_points, 55)
        self.assertEqual(
            self.History.search_count([("pos_order_id", "=", paid_order.id), ("transaction_type", "=", "migration")]),
            1,
        )
        self.assertEqual(
            self.History.search_count([("pos_order_id", "=", draft_order.id)]),
            0,
        )

        # Second run is idempotent: partner stays at 55
        self.Partner.run_historical_loyalty_migration(dry_run=False)
        self.assertEqual(partner.loyalty_points, 55)

    def test_02_refund_clamps_points_at_zero(self):
        partner = self.Partner.create({"name": "Refund Customer", "loyalty_points": 10})
        applied = partner._adjust_loyalty_points(-25)
        self.assertEqual(applied, -10)
        self.assertEqual(partner.loyalty_points, 0)
