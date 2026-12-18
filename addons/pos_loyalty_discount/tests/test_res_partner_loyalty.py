# -*- coding: utf-8 -*-
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestResPartnerLoyalty(TransactionCase):
    """Test customer loyalty points, computed tiers, and validation."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Loyalty Test Customer"})

    def test_01_default_new_customer_is_bronze(self):
        self.assertEqual(self.partner.loyalty_points, 0)
        self.assertEqual(self.partner.loyalty_tier, "bronze")

    def test_02_tier_thresholds_upgrade_and_downgrade(self):
        cases = [
            (0, "bronze"),
            (499, "bronze"),
            (500, "silver"),
            (1999, "silver"),
            (2000, "gold"),
            (4999, "gold"),
            (5000, "platinum"),
            (7500, "platinum"),
            (400, "bronze"),  # downgrade
        ]
        for points, expected_tier in cases:
            self.partner.loyalty_points = points
            self.assertEqual(
                self.partner.loyalty_tier,
                expected_tier,
                f"Expected tier {expected_tier} for {points} points",
            )

    def test_03_next_tier_info(self):
        self.partner.loyalty_points = 350
        info = self.partner.get_next_tier_info()
        self.assertEqual(info["next_tier"], "silver")
        self.assertEqual(info["points_needed"], 150)

        self.partner.loyalty_points = 5000
        top_info = self.partner.get_next_tier_info()
        self.assertFalse(top_info["next_tier"])
        self.assertEqual(top_info["points_needed"], 0)

    def test_04_negative_loyalty_points_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            self.partner.loyalty_points = -1
