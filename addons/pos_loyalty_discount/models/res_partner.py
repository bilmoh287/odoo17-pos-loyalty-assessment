 # -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

LOYALTY_TIER_SELECTION = [
    ("bronze", "Bronze"),
    ("silver", "Silver"),
    ("gold", "Gold"),
    ("platinum", "Platinum"),
]

# Ordered from highest threshold to lowest so tier lookup is a single pass.
LOYALTY_TIER_THRESHOLDS = [
    ("platinum", 5000),
    ("gold", 2000),
    ("silver", 500),
    ("bronze", 0),
]


class ResPartner(models.Model):
    """Extend res.partner with loyalty points and computed loyalty tier."""

    _inherit = "res.partner"

    loyalty_points = fields.Integer(
        string="Loyalty Points",
        default=0,
        help="Current accumulated loyalty points for this customer.",
    )
    loyalty_tier = fields.Selection(
        selection=LOYALTY_TIER_SELECTION,
        string="Loyalty Tier",
        compute="_compute_loyalty_tier",
        store=True,
        readonly=True,
        default="bronze",
        help="Automatically computed from the customer's loyalty points.",
    )
    loyalty_history_ids = fields.One2many(
        comodel_name="pos.loyalty.history",
        inverse_name="partner_id",
        string="Loyalty History",
        readonly=True,
    )

    @api.model
    def _get_tier_for_points(self, points):
        """Return the loyalty tier key corresponding to a point balance."""
        safe_points = max(int(points or 0), 0)
        for tier, threshold in LOYALTY_TIER_THRESHOLDS:
            if safe_points >= threshold:
                return tier
        return "bronze"

    @api.depends("loyalty_points")
    def _compute_loyalty_tier(self):
        for partner in self:
            partner.loyalty_tier = self._get_tier_for_points(partner.loyalty_points)

    @api.constrains("loyalty_points")
    def _check_loyalty_points_non_negative(self):
        for partner in self:
            if partner.loyalty_points < 0:
                raise ValidationError(
                    _("Loyalty points cannot be negative (got %s).", partner.loyalty_points)
                )

    def get_next_tier_info(self):
        """Return next tier key, label, and points needed for a single partner."""
        self.ensure_one()
        current_points = max(self.loyalty_points or 0, 0)
        ascending = list(reversed(LOYALTY_TIER_THRESHOLDS))
        labels = dict(LOYALTY_TIER_SELECTION)
        for tier, threshold in ascending:
            if current_points < threshold:
                return {
                    "next_tier": tier,
                    "next_tier_label": labels[tier],
                    "points_needed": threshold - current_points,
                    "next_threshold": threshold,
                }
        return {
            "next_tier": False,
            "next_tier_label": False,
            "points_needed": 0,
            "next_threshold": False,
        }

    @api.model
    def get_pos_loyalty_details(self, partner_id):
        """Return loyalty status, next-tier progress, and recent history for POS popup."""
        partner = self.browse(partner_id).exists()
        if not partner:
            return {"found": False, "history": []}

        next_info = partner.get_next_tier_info()
        history_records = self.env["pos.loyalty.history"].search(
            [("partner_id", "=", partner.id)],
            order="create_date desc, id desc",
            limit=20,
        )
        labels = dict(LOYALTY_TIER_SELECTION)
        return {
            "found": True,
            "partner_id": partner.id,
            "partner_name": partner.name,
            "loyalty_points": partner.loyalty_points,
            "loyalty_tier": partner.loyalty_tier,
            "loyalty_tier_label": labels.get(partner.loyalty_tier, partner.loyalty_tier),
            "next_tier": next_info["next_tier"],
            "next_tier_label": next_info["next_tier_label"],
            "points_needed": next_info["points_needed"],
            "history": [
                {
                    "id": rec.id,
                    "create_date": fields.Datetime.to_string(rec.create_date),
                    "transaction_type": rec.transaction_type,
                    "points": rec.points,
                    "note": rec.note or "",
                }
                for rec in history_records
            ],
        }
