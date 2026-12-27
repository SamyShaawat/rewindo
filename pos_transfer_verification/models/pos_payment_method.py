from odoo import api, fields, models
from odoo.exceptions import ValidationError

PROVIDER = 'bank_transfer_alert'
# PORT: 20.0 uses the field payment_provider and the method
# _get_terminal_provider_selection.
PROVIDER_FIELD = 'use_payment_terminal'


class PosPaymentMethod(models.Model):
    _inherit = 'pos.payment.method'

    transfer_account_id = fields.Many2one(
        'pos.transfer.account', string="Receiving Account", check_company=True,
        ondelete='restrict')

    def _get_payment_terminal_selection(self):
        return super()._get_payment_terminal_selection() + [
            (PROVIDER, self.env._("Bank Transfer Alert"))]

    # PORT: 20.0 adds our fields to _get_write_forbidden_fields; 18.0 already
    # locks every field but sequence during an open session.

    # PORT: 20.0 core sets _check_company_auto on this model, so check_company
    # is enforced there; 18.0 needs the call, and company_id as a trigger.
    @api.constrains(PROVIDER_FIELD, 'transfer_account_id', 'company_id')
    def _check_transfer_account(self):
        self._check_company(['transfer_account_id'])
        for method in self:
            if method[PROVIDER_FIELD] == PROVIDER and not method.transfer_account_id:
                raise ValidationError(self.env._(
                    "Choose the receiving account of this payment method."))
