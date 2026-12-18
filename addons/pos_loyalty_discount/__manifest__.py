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
        "views/res_partner_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [],
    },
    "installable": True,
    "application": False,
}
