# Odoo 17 POS Loyalty Discount Assessment

Implementation of the **`pos_loyalty_discount`** custom Odoo 17 Point of Sale module for the ETTA Solutions PLC (Zoorya ERP) technical assessment.

## Quick Start (Docker Compose)

```powershell
# 1. Start PostgreSQL 15 + Odoo 17
docker compose up -d

# 2. Access Odoo at http://localhost:8069
#    (Create database e.g. odoo17_pos_dev with Demo Data enabled)

# 3. Install pos_loyalty_discount
docker exec odoo17_app odoo -c /etc/odoo/odoo.conf -d odoo17_pos_dev -i pos_loyalty_discount --http-port=8070 --stop-after-init

# 4. Run automated tests
docker exec odoo17_app odoo -c /etc/odoo/odoo.conf -d odoo17_pos_dev --test-tags /pos_loyalty_discount --http-port=8070 --stop-after-init
```

For full module, API, migration, and architecture documentation, see [addons/pos_loyalty_discount/README.md](addons/pos_loyalty_discount/README.md).
