# -*- coding: utf-8 -*-
import json

from odoo.tests.common import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestLoyaltyApi(HttpCase):
    """Test JSON-RPC endpoints for loyalty status and bonus points."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({
            "name": "API Loyalty Customer",
            "loyalty_points": 450,
        })
        pos_manager_group = cls.env.ref("point_of_sale.group_pos_manager")
        cls.api_user = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Loyalty API Test User",
            "login": "loyalty_api_test",
            "password": "loyalty_test_password",
            "groups_id": [(6, 0, [pos_manager_group.id])],
        })

    def _call_jsonrpc(self, route, params):
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": params,
            "id": 1,
        }
        response = self.url_open(
            route,
            data=json.dumps(payload),
            headers={"Content-Type": "application/json"},
        )
        return response, response.json()

    def test_01_unauthenticated_request_rejected(self):
        self.authenticate(None, None)
        response, data = self._call_jsonrpc("/api/loyalty/status", {"partner_id": self.partner.id})
        self.assertEqual(response.status_code, 200)
        self.assertIn("error", data)

    def test_02_status_valid_and_missing_customer(self):
        self.authenticate("loyalty_api_test", "loyalty_test_password")
        _, ok_data = self._call_jsonrpc("/api/loyalty/status", {"partner_id": self.partner.id})
        result = ok_data["result"]
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["data"]["loyalty_points"], 450)
        self.assertEqual(result["data"]["loyalty_tier"], "bronze")
        self.assertEqual(result["data"]["next_tier"], "silver")
        self.assertEqual(result["data"]["points_needed"], 50)

        _, missing_data = self._call_jsonrpc("/api/loyalty/status", {"partner_id": 99999999})
        self.assertEqual(missing_data["result"]["status"], "error")
        self.assertEqual(missing_data["result"]["code"], "not_found")

    def test_03_add_bonus_points_validation_and_success(self):
        self.authenticate("loyalty_api_test", "loyalty_test_password")
        _, bad_data = self._call_jsonrpc(
            "/api/loyalty/add_points",
            {"partner_id": self.partner.id, "points": -10},
        )
        self.assertEqual(bad_data["result"]["status"], "error")
        self.assertEqual(bad_data["result"]["code"], "invalid_input")

        _, ok_data = self._call_jsonrpc(
            "/api/loyalty/add_points",
            {"partner_id": self.partner.id, "points": 100, "note": "Promo bonus"},
        )
        result = ok_data["result"]
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["data"]["loyalty_points"], 550)
        self.assertEqual(result["data"]["loyalty_tier"], "silver")
