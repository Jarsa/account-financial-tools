# Copyright 2024 Jarsa (https://www.jarsa.com/)
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestExchangeMoveAnalytic(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.analytic_plan = cls.env["account.analytic.plan"].create(
            {"name": "Test Plan"}
        )
        cls.analytic_account = cls.env["account.analytic.account"].create(
            {
                "name": "Test Analytic Account",
                "plan_id": cls.analytic_plan.id,
            }
        )
        cls.other_currency = cls.setup_other_currency("EUR")

    def test_exchange_move_vals_get_invoice_analytic(self):
        invoice = self.init_invoice(
            "out_invoice", products=self.product_a, invoice_date="2024-01-01"
        )
        invoice.invoice_line_ids.analytic_distribution = {
            str(self.analytic_account.id): 100
        }
        invoice.action_post()
        receivable_line = invoice.line_ids.filtered(
            lambda line: line.account_id.account_type == "asset_receivable"
        )
        res = receivable_line._prepare_exchange_difference_move_vals(
            [{"amount_residual": 100.0}]
        )
        line_vals = [command[2] for command in res["move_values"]["line_ids"]]
        self.assertEqual(
            line_vals[1]["analytic_distribution"],
            {str(self.analytic_account.id): 100},
            "The exchange gain/loss line must take the analytic distribution "
            "from the invoice lines.",
        )

    def test_exchange_move_vals_no_analytic(self):
        invoice = self.init_invoice(
            "out_invoice", products=self.product_a, invoice_date="2024-01-01"
        )
        invoice.action_post()
        receivable_line = invoice.line_ids.filtered(
            lambda line: line.account_id.account_type == "asset_receivable"
        )
        res = receivable_line._prepare_exchange_difference_move_vals(
            [{"amount_residual": 100.0}]
        )
        line_vals = [command[2] for command in res["move_values"]["line_ids"]]
        self.assertNotIn(
            "analytic_distribution",
            line_vals[1],
            "Without analytic on the invoice the exchange line must not set "
            "a distribution.",
        )

    def test_exchange_move_from_foreign_currency_reconciliation(self):
        # Rate 3.0 on the invoice date and 2.0 on the payment date: paying the
        # invoice creates an exchange difference move.
        invoice = self._create_invoice_one_line(
            price_unit=300.0,
            product_id=self.product_a,
            tax_ids=[],
            currency_id=self.other_currency,
            invoice_date="2016-01-01",
        )
        invoice.invoice_line_ids.analytic_distribution = {
            str(self.analytic_account.id): 100
        }
        invoice.action_post()
        self._register_payment(invoice, payment_date="2017-01-01")
        self.assertEqual(invoice.payment_state, "paid")
        exchange_move = invoice.line_ids.matched_credit_ids.exchange_move_id
        self.assertEqual(len(exchange_move), 1)
        exchange_line = exchange_move.line_ids.filtered(
            lambda line: line.account_id.account_type != "asset_receivable"
        )
        self.assertEqual(
            exchange_line.analytic_distribution,
            {str(self.analytic_account.id): 100},
        )
        receivable_line = exchange_move.line_ids - exchange_line
        self.assertFalse(receivable_line.analytic_distribution)
