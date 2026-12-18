/** @odoo-module */

import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class LoyaltyDashboard extends Component {
    static template = "pos_loyalty_discount.LoyaltyDashboard";

    setup() {
        this.orm = useService("orm");
        this.state = useState({
            loading: true,
            stats: {
                tier_counts: { bronze: 0, silver: 0, gold: 0, platinum: 0 },
                total_members: 0,
                total_points: 0,
                total_discount_given: 0,
                loyalty_orders_count: 0,
                top_customers: [],
            },
        });

        onWillStart(async () => {
            await this.loadStats();
        });
    }

    async loadStats() {
        this.state.loading = true;
        this.state.stats = await this.orm.call("res.partner", "get_loyalty_dashboard_stats", []);
        this.state.loading = false;
    }
}

registry.category("actions").add("pos_loyalty_discount.dashboard", LoyaltyDashboard);
