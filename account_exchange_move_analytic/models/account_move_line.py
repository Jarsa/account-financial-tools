# Copyright 2024 Jarsa (https://www.jarsa.com/)
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo import models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    def _prepare_reconciliation_single_partial(
        self, debit_values, credit_values, shadowed_aml_values=None
    ):
        # The line fixed by the exchange difference can be the invoice or the
        # payment one, so the invoice is looked up on both sides of the partial.
        res = super()._prepare_reconciliation_single_partial(
            debit_values, credit_values, shadowed_aml_values=shadowed_aml_values
        )
        exchange_values = res.get("exchange_values")
        if not exchange_values:
            return res
        invoice_lines = (
            (debit_values["aml"] | credit_values["aml"])
            .move_id.filtered(lambda move: move.journal_id.type in ("sale", "purchase"))
            .line_ids.filtered("analytic_distribution")
        )
        if not invoice_lines:
            return res
        for command in exchange_values["move_values"]["line_ids"]:
            vals = command[2]
            # The counterpart of the fixed line carries reconciled_lines_ids;
            # the other one is the exchange gain/loss line.
            if "reconciled_lines_ids" not in vals:
                vals.setdefault(
                    "analytic_distribution", invoice_lines[0].analytic_distribution
                )
        return res
