from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from .template import check_template


class PosTransferBankFormat(models.Model):
    _name = 'pos.transfer.bank.format'
    _description = "Bank Message Format"

    name = fields.Char(required=True)
    # Empty on built-in formats, which every company shares.
    company_id = fields.Many2one(
        'res.company', default=lambda self: self.env.company)
    sender_ids = fields.Char(
        string="SMS Senders", help="Sender names of the bank, separated by commas.")
    template = fields.Text(required=True)
    builtin = fields.Boolean(string="Built-in", readonly=True, copy=False)
    auto_allowed = fields.Boolean(string="Allow Automatic Use", copy=False)
    has_reference = fields.Boolean(compute='_compute_has_reference', store=True)
    template_changed_at = fields.Datetime(readonly=True, copy=False)

    @api.depends('template')
    def _compute_has_reference(self):
        for bank_format in self:
            bank_format.has_reference = '{reference}' in (bank_format.template or '')

    @api.constrains('template')
    def _check_template(self):
        for bank_format in self:
            try:
                check_template(bank_format.template)
            except ValueError:
                raise ValidationError(self.env._(
                    "Invalid message template. Use {amount} and {account} once "
                    "each, {sender}, {reference} and {when} at most once, with "
                    "text between any two, in at most 1,000 characters.")) from None

    @api.model_create_multi
    def create(self, vals_list):
        now = fields.Datetime.now()
        vals_list = [dict(vals, template_changed_at=now) for vals in vals_list]
        for vals in vals_list:
            if vals.get('builtin'):
                vals['company_id'] = False
        formats = super().create(vals_list)
        # Checked on the records, so that context defaults cannot get around it.
        if not self.env.su and any(formats.mapped('builtin')):
            self._raise_builtin()
        if any(f.auto_allowed and not f.builtin for f in formats):
            self._raise_auto_with_template()
        return formats

    def write(self, vals):
        protected = {'builtin', 'company_id', 'template_changed_at'}
        if not self.env.su and (protected & vals.keys() or any(self.mapped('builtin'))):
            self._raise_builtin()
        if 'template' not in vals:
            return super().write(vals)
        changed = self.filtered(lambda f: f.template != vals['template'])
        if vals.get('auto_allowed') and not all(changed.mapped('builtin')):
            self._raise_auto_with_template()
        result = super().write(vals)
        now = fields.Datetime.now()
        for bank_format in changed:
            reset = {'template_changed_at': now}
            # Only the data file keeps automatic use on a built-in it updates.
            if not bank_format.builtin or 'auto_allowed' not in vals:
                reset['auto_allowed'] = False
            super(PosTransferBankFormat, bank_format).write(reset)
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_except_builtin(self):
        if not self.env.su and any(self.mapped('builtin')):
            self._raise_builtin()

    def _raise_builtin(self):
        raise AccessError(self.env._(
            "Built-in bank formats and protected fields cannot be changed."))

    def _raise_auto_with_template(self):
        raise ValidationError(self.env._(
            "Save the template first, then allow automatic use."))
