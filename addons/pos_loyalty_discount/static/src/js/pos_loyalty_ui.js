/** @odoo-module */

import { OrderWidget } from "@point_of_sale/app/generic_components/order_widget/order_widget";
import { ActionpadWidget } from "@point_of_sale/app/screens/product_screen/action_pad/action_pad";
import { PartnerLine } from "@point_of_sale/app/screens/partner_list/partner_line/partner_line";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { LoyaltyHistoryPopup } from "./loyalty_history_popup";
import { TIER_META } from "./pos_store";

patch(ActionpadWidget.prototype, {
    setup() {
        super.setup(...arguments);
        this.pos = usePos();
        this.popup = useService("popup");
        this.orm = useService("orm");
    },

    get partnerLoyaltyMeta() {
        const tier = this.props.partner?.loyalty_tier || "bronze";
        return this.pos.getLoyaltyTierMeta(tier);
    },

    async onClickLoyaltyHistory() {
        const partner = this.props.partner;
        if (!partner) {
            return;
        }
        const meta = this.pos.getLoyaltyTierMeta(partner.loyalty_tier || "bronze");
        const fallbackProgress = this.pos.getNextTierProgress(partner.loyalty_points || 0);
        let details = {
            partnerName: partner.name,
            loyaltyPoints: partner.loyalty_points || 0,
            tierLabel: meta.label,
            tierCssClass: meta.cssClass,
            nextTierLabel: fallbackProgress.nextTierLabel,
            pointsNeeded: fallbackProgress.pointsNeeded,
            history: [],
            offlineWarning: false,
        };

        try {
            const res = await this.orm.call("res.partner", "get_pos_loyalty_details", [partner.id]);
            if (res && res.found) {
                const liveMeta = this.pos.getLoyaltyTierMeta(res.loyalty_tier || "bronze");
                details = {
                    partnerName: res.partner_name,
                    loyaltyPoints: res.loyalty_points,
                    tierLabel: liveMeta.label,
                    tierCssClass: liveMeta.cssClass,
                    nextTierLabel: res.next_tier_label,
                    pointsNeeded: res.points_needed,
                    history: res.history || [],
                    offlineWarning: false,
                };
            }
        } catch (_err) {
            details.offlineWarning = true;
        }

        await this.popup.add(LoyaltyHistoryPopup, details);
    },
});

patch(OrderWidget.prototype, {
    setup() {
        super.setup(...arguments);
        this.pos = usePos();
    },

    get loyaltySummary() {
        const order = this.pos.get_order();
        if (!order || !order.get_partner()) {
            return null;
        }
        const partner = order.get_partner();
        const tierMeta = this.pos.getLoyaltyTierMeta(partner.loyalty_tier || "bronze");
        return {
            tierLabel: tierMeta.label,
            tierCssClass: tierMeta.cssClass,
            discountPct: order.loyalty_discount_percentage || 0,
            discountAmt: order.loyalty_discount_amount || 0,
            expectedPoints: order.get_expected_loyalty_points(),
        };
    },
});

patch(PartnerLine.prototype, {
    get partnerLoyaltyMeta() {
        const tier = this.props.partner?.loyalty_tier || "bronze";
        return TIER_META[tier] || TIER_META.bronze;
    },
});
