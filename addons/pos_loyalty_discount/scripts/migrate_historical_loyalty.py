# -*- coding: utf-8 -*-
"""
Idempotent historical POS loyalty point migration script.

Usage (via Odoo shell inside Docker):
  Dry-run:
    docker exec -i odoo17_app odoo shell -c /etc/odoo/odoo.conf -d odoo17_pos_dev --no-http < addons/pos_loyalty_discount/scripts/migrate_historical_loyalty.py

  Or invoke directly in Python / Odoo shell:
    env['res.partner'].run_historical_loyalty_migration(dry_run=True)
    env['res.partner'].run_historical_loyalty_migration(dry_run=False)
    env.cr.commit()
"""
import os

dry_run = os.environ.get("LOYALTY_MIGRATION_DRY_RUN", "1").lower() in ("1", "true", "yes")
result = env["res.partner"].run_historical_loyalty_migration(dry_run=dry_run)
print("Migration Summary:", result)
if not dry_run:
    env.cr.commit()
    print("Committed historical loyalty migration.")
else:
    env.cr.rollback()
    print("Dry-run complete (no database changes committed).")
