# POS Loyalty Discount (`pos_loyalty_discount`)

Custom **Odoo 17** Point of Sale module implementing a tiered customer loyalty program with automatic POS discounts, real-time OWL UI feedback, an auditable point history ledger, authenticated JSON-RPC integration, and idempotent historical data migration.

---

## 1. Dependencies
- **Odoo Version:** `17.0`
- **Module Dependencies:** `point_of_sale`
- **Database:** PostgreSQL 15+

---

## 2. Installation & Upgrade

1. Ensure `addons/` is included in your `addons_path` in `odoo.conf`.
2. Install the module:
   ```bash
   odoo -c /etc/odoo/odoo.conf -d <database> -i pos_loyalty_discount --stop-after-init
   ```
3. Upgrade after code changes:
   ```bash
   odoo -c /etc/odoo/odoo.conf -d <database> -u pos_loyalty_discount --stop-after-init
   ```

*(With Docker Compose in this repository: `docker exec odoo17_app odoo -c /etc/odoo/odoo.conf -d odoo17_pos_dev -u pos_loyalty_discount --http-port=8070 --stop-after-init`)*

---

## 3. Business Rules & Assumptions

- **Loyalty Tiers (Single Source of Truth in `models/res_partner.py`):**
  - **Bronze:** `0 – 499` points
  - **Silver:** `500 – 1,999` points
  - **Gold:** `2,000 – 4,999` points
  - **Platinum:** `5,000+` points
- **Points Earning:** `1` point per `100 ETB` spent, floor-rounded (`int(amount_total // 100)`) on post-tax, post-discount `amount_total` when the order is `paid` / `done` / `invoiced`.
- **Refunds:** Deduct points (`int(abs(amount_total) // 100)`), clamped so a customer's balance never drops below `0`.
- **Discount Rule Selection:** Among active `pos.discount.rule` records matching the customer's `loyalty_tier`, `company_id`, and `minimum_order_amount <= order_amount`, the rule with the highest `discount_percentage` is selected. Loyalty discounts are not stacked on lines that already carry a discount.

---

## 4. Data Models

| Model | Type | Purpose |
| :--- | :--- | :--- |
| `res.partner` | Inherited | Adds `loyalty_points`, stored computed `loyalty_tier`, `loyalty_history_ids`, concurrency-safe `_adjust_loyalty_points()`, and `run_historical_loyalty_migration()`. |
| `pos.discount.rule` | New | Configurable rules (`name`, `loyalty_tier`, `discount_percentage`, `minimum_order_amount`, `active`, `company_id`). |
| `pos.loyalty.history` | New | Append-only ledger (`partner_id`, `pos_order_id`, `points`, `transaction_type`, `note`, `company_id`) with SQL `UNIQUE(pos_order_id, transaction_type)` for idempotency. |
| `pos.order` | Inherited | Records `loyalty_rule_id`, `loyalty_discount_percentage`, `loyalty_discount_amount`, and `loyalty_points_earned`; applies authoritative server-side discount & points on order sync/payment. |
| `pos.session` | Inherited | Loads `loyalty_points`, `loyalty_tier`, and active `pos.discount.rule` records into the POS OWL frontend. |

---

## 5. JSON-RPC API Documentation

All endpoints require an authenticated Odoo session (`auth="user"`).

### `POST /api/loyalty/status`
- **Permission:** `point_of_sale.group_pos_user`
- **Request:**
  ```json
  {
    "jsonrpc": "2.0",
    "method": "call",
    "params": { "partner_id": 42 },
    "id": 1
  }
  ```
- **Success Response:**
  ```json
  {
    "jsonrpc": "2.0",
    "id": 1,
    "result": {
      "status": "ok",
      "data": {
        "partner_id": 42,
        "name": "Customer Name",
        "loyalty_points": 450,
        "loyalty_tier": "bronze",
        "next_tier": "silver",
        "points_needed": 50
      }
    }
  }
  ```

### `POST /api/loyalty/add_points`
- **Permission:** `point_of_sale.group_pos_manager`
- **Request:**
  ```json
  {
    "jsonrpc": "2.0",
    "method": "call",
    "params": { "partner_id": 42, "points": 100, "note": "Promo bonus" },
    "id": 2
  }
  ```
- **Error Responses:** Structured `{ "status": "error", "code": "invalid_input | not_found | forbidden", "message": "..." }`.

---

## 6. Historical Data Migration

Always back up PostgreSQL and run a **dry-run** first:

```powershell
# Dry-run (no DB commit)
docker exec -i odoo17_app odoo shell -c /etc/odoo/odoo.conf -d odoo17_pos_dev --no-http < addons/pos_loyalty_discount/scripts/migrate_historical_loyalty.py
```

To commit changes, set `LOYALTY_MIGRATION_DRY_RUN=0` inside the container environment when invoking the script. Re-running is idempotent.

---

## 7. Running Tests

```powershell
docker exec odoo17_app odoo -c /etc/odoo/odoo.conf -d odoo17_pos_dev --test-tags /pos_loyalty_discount --http-port=8070 --stop-after-init
```

Test suites included:
- `tests/test_res_partner_loyalty.py` — Tier computation, upgrades/downgrades, next-tier info, negative-point validation.
- `tests/test_discount_rule_and_order.py` — Rule constraints, priority selection, POS order discount & idempotent point awards.
- `tests/test_loyalty_api.py` — Unauthenticated rejection, status lookup, missing partner, invalid input, bonus point updates.
- `tests/test_migration_and_concurrency.py` — Dry-run migration, idempotent historical migration, refund zero-clamping.

---

## 8. Known Limitations
- **Offline POS:** While offline, the POS UI shows cached tier/rule previews and displays an offline notice in the History popup; live transaction history and authoritative point awards sync when connectivity returns.
- **Optional Bonus Challenges:** Kitchen Display System (KDS) Platinum notifications and a standalone loyalty statistics dashboard widget are not included in this core release (multi-company support for rules and history *is* included).
