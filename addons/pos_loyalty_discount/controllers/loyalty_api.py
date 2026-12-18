# -*- coding: utf-8 -*-
import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class LoyaltyApiController(http.Controller):
    """Authenticated JSON-RPC endpoints for external loyalty integration."""

    @staticmethod
    def _error_response(code, message):
        return {
            "status": "error",
            "code": code,
            "message": message,
        }

    @http.route("/api/loyalty/status", type="json", auth="user", methods=["POST"], csrf=False)
    def get_loyalty_status(self, partner_id=None, **kwargs):
        """Query a customer's loyalty points, tier, and next-tier progress."""
        if not request.env.user.has_group("point_of_sale.group_pos_user"):
            return self._error_response("forbidden", "POS User access is required.")

        if not isinstance(partner_id, int) or isinstance(partner_id, bool) or partner_id <= 0:
            return self._error_response("invalid_input", "partner_id must be a positive integer.")

        partner = request.env["res.partner"].browse(partner_id).exists()
        if not partner:
            return self._error_response("not_found", f"Customer with id {partner_id} was not found.")

        next_info = partner.get_next_tier_info()
        return {
            "status": "ok",
            "data": {
                "partner_id": partner.id,
                "name": partner.name,
                "loyalty_points": partner.loyalty_points,
                "loyalty_tier": partner.loyalty_tier,
                "next_tier": next_info["next_tier"],
                "points_needed": next_info["points_needed"],
            },
        }

    @http.route("/api/loyalty/add_points", type="json", auth="user", methods=["POST"], csrf=False)
    def add_bonus_points(self, partner_id=None, points=None, note="External bonus points", **kwargs):
        """Add bonus loyalty points to a customer and record an auditable history entry."""
        if not request.env.user.has_group("point_of_sale.group_pos_manager"):
            return self._error_response("forbidden", "POS Manager access is required to award bonus points.")

        if not isinstance(partner_id, int) or isinstance(partner_id, bool) or partner_id <= 0:
            return self._error_response("invalid_input", "partner_id must be a positive integer.")

        if not isinstance(points, int) or isinstance(points, bool) or points <= 0:
            return self._error_response("invalid_input", "points must be a positive integer.")

        partner = request.env["res.partner"].browse(partner_id).exists()
        if not partner:
            return self._error_response("not_found", f"Customer with id {partner_id} was not found.")

        # Lock partner row inside the current transaction to prevent lost updates
        # when concurrent sessions or API calls modify loyalty_points.
        request.env.cr.execute(
            "SELECT loyalty_points FROM res_partner WHERE id = %s FOR UPDATE",
            (partner.id,),
        )
        row = request.env.cr.fetchone()
        current_points = row[0] if row else 0
        new_points = current_points + points

        # Authorized POS Managers may not hold base.group_partner_manager;
        # sudo() is scoped strictly to updating loyalty_points after the group check above.
        partner.sudo().write({"loyalty_points": new_points})
        request.env["pos.loyalty.history"].create({
            "partner_id": partner.id,
            "points": points,
            "transaction_type": "bonus",
            "note": str(note or "External bonus points")[:255],
            "company_id": request.env.company.id,
        })

        _logger.info(
            "User %s added %s bonus points to partner %s (new balance=%s, tier=%s)",
            request.env.user.login,
            points,
            partner.id,
            partner.loyalty_points,
            partner.loyalty_tier,
        )

        return {
            "status": "ok",
            "data": {
                "partner_id": partner.id,
                "name": partner.name,
                "added_points": points,
                "loyalty_points": partner.loyalty_points,
                "loyalty_tier": partner.loyalty_tier,
            },
        }
