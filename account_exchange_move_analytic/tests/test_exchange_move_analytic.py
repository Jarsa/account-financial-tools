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
        # Rate 3.0 from 2015-12-31 and 2.0 from 2016-12-31
        cls.other_currency = cls.setup_other_currency("EUR")
        cls.distribution = {str(cls.analytic_account.id): 100}

    def _pay_invoice(self, move_type, invoice_date, payment_date, analytic=True):
        invoice = self._create_invoice_one_line(
            move_type=move_type,
            price_unit=300.0,
            product_id=self.product_a,
            tax_ids=[],
            currency_id=self.other_currency,
            invoice_date=invoice_date,
        )
        if analytic:
            invoice.invoice_line_ids.analytic_distribution = self.distribution
        invoice.action_post()
        self._register_payment(invoice, payment_date=payment_date)
        self.assertEqual(invoice.payment_state, "paid")
        partials = invoice.line_ids.matched_debit_ids | (
            invoice.line_ids.matched_credit_ids
        )
        exchange_move = partials.exchange_move_id
        self.assertEqual(len(exchange_move), 1)
        fixed_line = exchange_move.line_ids.reconciled_lines_ids
        gain_loss_line = exchange_move.line_ids.filtered(
            lambda line: line.account_id != fixed_line.account_id
        )
        return invoice, fixed_line, gain_loss_line

    def test_customer_invoice_payment_line_fixed(self):
        invoice, fixed_line, gain_loss_line = self._pay_invoice(
            "out_invoice", "2016-01-01", "2017-01-01"
        )
        self.assertNotEqual(fixed_line.move_id, invoice)
        self.assertEqual(gain_loss_line.analytic_distribution, self.distribution)
        counterpart_line = gain_loss_line.move_id.line_ids - gain_loss_line
        self.assertFalse(counterpart_line.analytic_distribution)

    def test_customer_invoice_invoice_line_fixed(self):
        invoice, fixed_line, gain_loss_line = self._pay_invoice(
            "out_invoice", "2017-01-01", "2016-01-01"
        )
        self.assertEqual(fixed_line.move_id, invoice)
        self.assertEqual(gain_loss_line.analytic_distribution, self.distribution)
        counterpart_line = gain_loss_line.move_id.line_ids - gain_loss_line
        self.assertFalse(counterpart_line.analytic_distribution)

    def test_vendor_bill(self):
        invoice, fixed_line, gain_loss_line = self._pay_invoice(
            "in_invoice", "2016-01-01", "2017-01-01"
        )
        self.assertNotEqual(fixed_line.move_id, invoice)
        self.assertEqual(gain_loss_line.analytic_distribution, self.distribution)
        counterpart_line = gain_loss_line.move_id.line_ids - gain_loss_line
        self.assertFalse(counterpart_line.analytic_distribution)

    def test_invoice_without_analytic(self):
        _invoice, _fixed_line, gain_loss_line = self._pay_invoice(
            "out_invoice", "2016-01-01", "2017-01-01", analytic=False
        )
        self.assertFalse(
            any(gain_loss_line.move_id.line_ids.mapped("analytic_distribution"))
        )
