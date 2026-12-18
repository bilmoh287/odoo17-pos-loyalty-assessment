/** @odoo-module */

import { Order } from "@point_of_sale/app/store/models";
import { patch } from "@web/core/utils/patch";

patch(Order.prototype, {
    setup(_defaultObj, options) {
        super.setup(...arguments);
        this.loyalty_rule_id = this.loyalty_rule_id || false;
        this.loyalty_discount_percentage = this.loyalty_discount_percentage || 0;
        this.loyalty_discount_amount = this.loyalty_discount_amount || 0;
    },

    export_as_JSON() {
        const json = super.export_as_JSON(...arguments);
        json.loyalty_rule_id = this.loyalty_rule_id || false;
        json.loyalty_discount_percentage = this.loyalty_discount_percentage || 0;
        json.loyalty_discount_amount = this.loyalty_discount_amount || 0;
        return json;
    },

    get_base_amount_before_loyalty() {
        return this.get_orderlines().reduce(
            (sum, line) => sum + line.get_unit_price() * line.get_quantity(),
            0
        );
    },

    apply_loyalty_discount() {
        const partner = this.get_partner();
        const baseAmount = this.get_base_amount_before_loyalty();
        const rule = partner
            ? this.pos.getApplicableLoyaltyRule(partner.loyalty_tier || "bronze", baseAmount)
            : null;

        const discountPct = rule ? rule.discount_percentage : 0;
        this.loyalty_rule_id = rule ? rule.id : false;
        this.loyalty_discount_percentage = discountPct;
        this.loyalty_discount_amount = Number(((baseAmount * discountPct) / 100).toFixed(2));

        for (const line of this.get_orderlines()) {
            line.set_discount(discountPct);
        }
    },

    set_partner(partner) {
        super.set_partner(...arguments);
        this.apply_loyalty_discount();
    },

    async add_product(product, options) {
        const line = await super.add_product(...arguments);
        if (this.get_partner()) {
            this.apply_loyalty_discount();
        }
        return line;
    },

    get_expected_loyalty_points() {
        if (!this.get_partner()) {
            return 0;
        }
        const total = Math.max(this.get_total_with_tax(), 0);
        return Math.floor(total / 100);
    },
});
