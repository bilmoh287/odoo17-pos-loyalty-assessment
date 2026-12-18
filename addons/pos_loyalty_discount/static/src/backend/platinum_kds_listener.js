/** @odoo-module */

import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";

export const platinumKdsService = {
    dependencies: ["bus_service", "notification"],
    start(env, { bus_service, notification }) {
        bus_service.subscribe("pos_loyalty_discount/kds_platinum", (payload) => {
            notification.add(
                _t("VIP Platinum Order %s placed by %s!", payload.order_name || "", payload.partner_name || ""),
                {
                    title: _t("KDS Platinum VIP Alert"),
                    type: "info",
                    sticky: true,
                }
            );
        });
    },
};

registry.category("services").add("pos_loyalty_discount.platinum_kds", platinumKdsService);
