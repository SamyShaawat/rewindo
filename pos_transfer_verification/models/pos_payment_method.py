from odoo import api, fields, models
from odoo.exceptions import ValidationError

PROVIDER = 'bank_transfer_alert'
# PORT: 19.0/18.0 use the field use_payment_terminal and the method
# _get_payment_terminal_selection.
PROVIDER_FIELD = 'payment_provider'


class PosPaymentMethod(models.Model):
    _inherit = 'pos.payment.method'

    transfer_account_id = fields.Many2one(
        'pos.transfer.account', string="Receiving Account", check_company=True,
        ondelete='restrict')

    def _get_terminal_provider_selection(self):
        return super()._get_terminal_provider_selection() + [
            (PROVIDER, self.env._("Bank Transfer Alert"))]

    # PORT: 20.0 only; 19.0/18.0 already lock every field during a session.
    def _get_write_forbidden_fields(self):
        return super()._get_write_forbidden_fields() | {
            'payment_method_type', PROVIDER_FIELD, 'transfer_account_id'}

    @api.constrains(PROVIDER_FIELD, 'transfer_account_id')
    def _check_transfer_account(self):
        for method in self:
            if method[PROVIDER_FIELD] == PROVIDER and not method.transfer_account_id:
                raise ValidationError(self.env._(
                    "Choose the receiving account of this payment method."))
