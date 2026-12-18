# -*- coding: utf-8 -*-
{
    "name": "POS Loyalty Discount",
    "version": "17.0.1.0.0",
    "category": "Sales/Point of Sale",
    "summary": "Tiered customer loyalty points and automatic POS discounts",
    "description": """
Custom Odoo 17 Point of Sale module implementing:
- Customer loyalty points and automatic tier calculation (Bronze, Silver, Gold, Platinum)
- Configurable tier-based POS discount rules
- Real-time POS UI badges, discount preview, and point history popup
- Authenticated JSON-RPC integration endpoints and historical data migration
    """,
    "author": "Zoorya ERP Assessment",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/default_discount_rules.xml",
        "views/res_partner_views.xml",
        "views/pos_discount_rule_views.xml",
        "views/pos_order_views.xml",
        "views/loyalty_dashboard_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "pos_loyalty_discount/static/src/backend/**/*",
        ],
        "point_of_sale._assets_pos": [
            "pos_loyalty_discount/static/src/js/**/*",
            "pos_loyalty_discount/static/src/xml/**/*",
            "pos_loyalty_discount/static/src/css/**/*",
        ],
    },
    "installable": True,
    "application": False,
}
