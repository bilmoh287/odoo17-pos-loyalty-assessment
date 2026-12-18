# -*- coding: utf-8 -*-
from odoo import models


class PosSession(models.Model):
    """Load loyalty fields and active discount rules into the POS frontend."""

    _inherit = "pos.session"

    def _pos_ui_models_to_load(self):
        result = super()._pos_ui_models_to_load()
        if "pos.discount.rule" not in result:
            result.append("pos.discount.rule")
        return result

    def _loader_params_res_partner(self):
        result = super()._loader_params_res_partner()
        fields_list = result["search_params"]["fields"]
        for field_name in ("loyalty_points", "loyalty_tier"):
            if field_name not in fields_list:
                fields_list.append(field_name)
        return result

    def _loader_params_pos_discount_rule(self):
        return {
            "search_params": {
                "domain": [
                    ("active", "=", True),
                    ("company_id", "in", [self.company_id.id, False]),
                ],
                "fields": [
                    "name",
                    "loyalty_tier",
                    "discount_percentage",
                    "minimum_order_amount",
                ],
                "order": "discount_percentage desc, minimum_order_amount desc, id asc",
            },
        }

    def _get_pos_ui_pos_discount_rule(self, params):
        return self.env["pos.discount.rule"].search_read(**params["search_params"])
