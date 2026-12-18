/** @odoo-module */

import { AbstractAwaitablePopup } from "@point_of_sale/app/popup/abstract_awaitable_popup";
import { _t } from "@web/core/l10n/translation";

export class LoyaltyHistoryPopup extends AbstractAwaitablePopup {
    static template = "pos_loyalty_discount.LoyaltyHistoryPopup";
    static defaultProps = {
        confirmText: _t("Close"),
        title: _t("Customer Loyalty Details"),
    };
}
