# Copyright 2024 Jarsa (https://www.jarsa.com/)
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo import models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    def _get_exchange_analytic_distribution(self):
        invoice_lines = self.move_id.filtered(
            lambda move: move.journal_id.type in ("sale", "purchase")
        ).line_ids.filtered("analytic_distribution")
        return invoice_lines[:1].analytic_distribution

    def _prepare_exchange_difference_move_vals(
        self, amounts_list, company=None, exchange_date=None, **kwargs
    ):
        if not kwargs.get("exchange_analytic_distribution"):
            distribution = self._get_exchange_analytic_distribution()
            if distribution:
                kwargs["exchange_analytic_distribution"] = distribution
        return super()._prepare_exchange_difference_move_vals(
            amounts_list, company=company, exchange_date=exchange_date, **kwargs
        )

    def _prepare_reconciliation_single_partial(
        self, debit_values, credit_values, shadowed_aml_values=None
    ):
        # The line fixed by the exchange difference can be the payment one, so
        # the invoice is looked up on both sides of the partial.
        res = super()._prepare_reconciliation_single_partial(
            debit_values, credit_values, shadowed_aml_values=shadowed_aml_values
        )
        exchange_values = res.get("exchange_values")
        if not exchange_values:
            return res
        distribution = (
            debit_values["aml"] | credit_values["aml"]
        )._get_exchange_analytic_distribution()
        if distribution:
            # Each fixed line adds two commands: the counterpart of the fixed
            # line and the exchange gain/loss line, which gets the analytic.
            for command in exchange_values["move_values"]["line_ids"][1::2]:
                command[2].setdefault("analytic_distribution", distribution)
        return res
