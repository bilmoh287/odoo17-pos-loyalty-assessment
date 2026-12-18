# -*- coding: utf-8 -*-
from odoo import fields, models


class PosLoyaltyHistory(models.Model):
    """Auditable ledger of customer loyalty point transactions."""

    _name = "pos.loyalty.history"
    _description = "POS Loyalty Point History"
    _order = "create_date desc, id desc"

    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Customer",
        required=True,
        ondelete="cascade",
        index=True,
    )
    pos_order_id = fields.Many2one(
        comodel_name="pos.order",
        string="POS Order",
        ondelete="set null",
        index=True,
    )
    points = fields.Integer(
        string="Points",
        required=True,
        help="Positive for earned/bonus points, negative for deductions/refunds.",
    )
    transaction_type = fields.Selection(
        selection=[
            ("order_earn", "POS Order Earned"),
            ("order_refund", "POS Order Refund"),
            ("bonus", "Bonus Points"),
            ("migration", "Historical Migration"),
        ],
        string="Transaction Type",
        required=True,
        index=True,
    )
    note = fields.Char(string="Note")
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        default=lambda self: self.env.company,
        required=True,
        index=True,
    )

    _sql_constraints = [
        (
            "unique_order_transaction_type",
            "UNIQUE(pos_order_id, transaction_type)",
            "Loyalty points have already been recorded for this POS order and transaction type.",
        ),
    ]
