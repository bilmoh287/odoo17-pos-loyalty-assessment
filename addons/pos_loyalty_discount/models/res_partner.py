 # -*- coding: utf-8 -*-
import logging

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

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

    def _adjust_loyalty_points(self, delta):
        """Concurrency-safe point adjustment using a row-level PostgreSQL lock.

        Clamps the resulting balance at 0 and returns the actual delta applied.
        """
        self.ensure_one()
        delta = int(delta or 0)
        if delta == 0:
            return 0

        self.env.cr.execute(
            "SELECT loyalty_points FROM res_partner WHERE id = %s FOR UPDATE",
            (self.id,),
        )
        row = self.env.cr.fetchone()
        current_points = row[0] if row else 0
        new_points = max(current_points + delta, 0)
        applied_delta = new_points - current_points
        if applied_delta != 0:
            self.sudo().write({"loyalty_points": new_points})
        return applied_delta

    @api.model
    def run_historical_loyalty_migration(self, dry_run=False):
        """Idempotently assign initial loyalty points from historical POS orders.

        Only considers orders in ('paid', 'done', 'invoiced') with amount_total > 0
        that have not yet been recorded in pos.loyalty.history.
        """
        PosOrder = self.env["pos.order"]
        History = self.env["pos.loyalty.history"]

        already_migrated_order_ids = set(
            History.search([
                ("pos_order_id", "!=", False),
                ("transaction_type", "in", ("order_earn", "migration")),
            ]).mapped("pos_order_id").ids
        )

        eligible_orders = PosOrder.search([
            ("state", "in", ("paid", "done", "invoiced")),
            ("partner_id", "!=", False),
            ("amount_total", ">", 0),
            ("id", "not in", list(already_migrated_order_ids)),
        ])

        summary = {
            "dry_run": bool(dry_run),
            "orders_scanned": len(eligible_orders),
            "orders_migrated": 0,
            "total_points_awarded": 0,
            "partners_updated": set(),
        }

        for order in eligible_orders:
            if order.refunded_order_ids:
                continue
            points = int(order.amount_total // 100)
            if points <= 0:
                continue

            summary["orders_migrated"] += 1
            summary["total_points_awarded"] += points
            summary["partners_updated"].add(order.partner_id.id)

            if not dry_run:
                applied = order.partner_id._adjust_loyalty_points(points)
                if applied > 0:
                    History.create({
                        "partner_id": order.partner_id.id,
                        "pos_order_id": order.id,
                        "points": applied,
                        "transaction_type": "migration",
                        "note": f"Historical migration for POS Order {order.name}",
                        "company_id": order.company_id.id,
                    })
                    order.loyalty_points_earned = applied

        summary["partners_updated"] = len(summary["partners_updated"])
        _logger.info(
            "Historical loyalty migration (dry_run=%s): scanned=%s, migrated=%s, points=%s, partners=%s",
            summary["dry_run"],
            summary["orders_scanned"],
            summary["orders_migrated"],
            summary["total_points_awarded"],
            summary["partners_updated"],
        )
        return summary

    @api.model
    def get_loyalty_dashboard_stats(self):
        """Return aggregated loyalty program statistics for the backend dashboard."""
        tier_counts = {key: 0 for key, _ in LOYALTY_TIER_SELECTION}
        groups = self.read_group(
            domain=[],
            fields=["loyalty_tier"],
            groupby=["loyalty_tier"],
        )
        for group in groups:
            tier_key = group.get("loyalty_tier")
            if tier_key in tier_counts:
                tier_counts[tier_key] = group.get("loyalty_tier_count", 0)

        total_points_group = self.read_group(
            domain=[("loyalty_points", ">", 0)],
            fields=["loyalty_points:sum"],
            groupby=[],
        )
        total_points = total_points_group[0]["loyalty_points"] if total_points_group else 0

        PosOrder = self.env["pos.order"]
        discount_group = PosOrder.read_group(
            domain=[("loyalty_discount_amount", ">", 0)],
            fields=["loyalty_discount_amount:sum"],
            groupby=[],
        )
        total_discount = round(
            discount_group[0]["loyalty_discount_amount"] if discount_group else 0.0, 2
        )
        loyalty_orders_count = PosOrder.search_count([("loyalty_rule_id", "!=", False)])

        top_customers = self.search_read(
            domain=[("loyalty_points", ">", 0)],
            fields=["name", "loyalty_points", "loyalty_tier"],
            order="loyalty_points desc, id asc",
            limit=5,
        )

        return {
            "tier_counts": tier_counts,
            "total_members": sum(tier_counts.values()),
            "total_points": int(total_points or 0),
            "total_discount_given": total_discount,
            "loyalty_orders_count": loyalty_orders_count,
            "top_customers": top_customers,
        }
