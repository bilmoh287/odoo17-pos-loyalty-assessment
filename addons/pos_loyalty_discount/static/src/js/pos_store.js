/** @odoo-module */

import { PosStore } from "@point_of_sale/app/store/pos_store";
import { patch } from "@web/core/utils/patch";

export const TIER_META = {
    bronze: { label: "Bronze", cssClass: "loyalty-badge-bronze", nextTier: "Silver", nextThreshold: 500 },
    silver: { label: "Silver", cssClass: "loyalty-badge-silver", nextTier: "Gold", nextThreshold: 2000 },
    gold: { label: "Gold", cssClass: "loyalty-badge-gold", nextTier: "Platinum", nextThreshold: 5000 },
    platinum: { label: "Platinum", cssClass: "loyalty-badge-platinum", nextTier: null, nextThreshold: null },
};

patch(PosStore.prototype, {
    async _processData(loadedData) {
        await super._processData(...arguments);
        this.discount_rules = loadedData["pos.discount.rule"] || [];
    },

    getLoyaltyTierMeta(tier) {
        return TIER_META[tier] || TIER_META.bronze;
    },

    getNextTierProgress(points) {
        const safePoints = Math.max(Math.floor(points || 0), 0);
        if (safePoints < 500) {
            return { nextTierLabel: "Silver", pointsNeeded: 500 - safePoints };
        }
        if (safePoints < 2000) {
            return { nextTierLabel: "Gold", pointsNeeded: 2000 - safePoints };
        }
        if (safePoints < 5000) {
            return { nextTierLabel: "Platinum", pointsNeeded: 5000 - safePoints };
        }
        return { nextTierLabel: null, pointsNeeded: 0 };
    },

    getApplicableLoyaltyRule(tier, orderAmount) {
        if (!tier || !this.discount_rules?.length) {
            return null;
        }
        const amount = Math.max(Number(orderAmount) || 0, 0);
        const matching = this.discount_rules.filter(
            (r) => r.loyalty_tier === tier && (r.minimum_order_amount || 0) <= amount
        );
        if (!matching.length) {
            return null;
        }
        matching.sort((a, b) => {
            if (b.discount_percentage !== a.discount_percentage) {
                return b.discount_percentage - a.discount_percentage;
            }
            return (b.minimum_order_amount || 0) - (a.minimum_order_amount || 0);
        });
        return matching[0];
    },
});
