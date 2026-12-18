# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .res_partner import LOYALTY_TIER_SELECTION


class PosDiscountRule(models.Model):
    """Configurable POS discount rules mapped to customer loyalty tiers."""

    _name = "pos.discount.rule"
    _description = "POS Loyalty Discount Rule"
    _order = "loyalty_tier, discount_percentage desc, minimum_order_amount desc, id"

    name = fields.Char(string="Rule Name", required=True)
    loyalty_tier = fields.Selection(
        selection=LOYALTY_TIER_SELECTION,
        string="Loyalty Tier",
        required=True,
        index=True,
    )
    discount_percentage = fields.Float(
        string="Discount (%)",
        required=True,
        default=0.0,
    )
    minimum_order_amount = fields.Float(
        string="Minimum Order Amount",
        default=0.0,
    )
    active = fields.Boolean(string="Active", default=True)
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        default=lambda self: self.env.company,
        required=True,
        index=True,
    )

    @api.constrains("discount_percentage")
    def _check_discount_percentage(self):
        for rule in self:
            if rule.discount_percentage < 0.0 or rule.discount_percentage > 100.0:
                raise ValidationError(
                    _("Discount percentage must be between 0 and 100 (got %s).", rule.discount_percentage)
                )

    @api.constrains("minimum_order_amount")
    def _check_minimum_order_amount(self):
        for rule in self:
            if rule.minimum_order_amount < 0.0:
                raise ValidationError(
                    _("Minimum order amount cannot be negative (got %s).", rule.minimum_order_amount)
                )

    @api.model
    def get_applicable_rule(self, tier, order_amount, company_id=None):
        """Return the single best active discount rule for a tier and order amount.

        Policy: among active rules matching tier and minimum_order_amount <= order_amount,
        select the highest discount_percentage (tie-breaker: highest minimum_order_amount).
        """
        if not tier:
            return self.browse()
        target_company_id = company_id or self.env.company.id
        domain = [
            ("active", "=", True),
            ("loyalty_tier", "=", tier),
            ("minimum_order_amount", "<=", max(float(order_amount or 0.0), 0.0)),
            ("company_id", "in", [target_company_id, False]),
        ]
        return self.search(
            domain,
            order="discount_percentage desc, minimum_order_amount desc, id asc",
            limit=1,
        )

    @api.model
    def compute_discount_amount(self, order_amount, discount_percentage):
        """Return the monetary discount amount rounded to 2 decimal places."""
        safe_amount = max(float(order_amount or 0.0), 0.0)
        safe_pct = min(max(float(discount_percentage or 0.0), 0.0), 100.0)
        return round(safe_amount * (safe_pct / 100.0), 2)
