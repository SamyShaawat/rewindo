import hashlib
import hmac
import secrets

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


class PosTransferAccount(models.Model):
    _name = 'pos.transfer.account'
    _description = "Transfer Receiving Account"
    _check_company_auto = True

    name = fields.Char(required=True)
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    journal_id = fields.Many2one(
        'account.journal', string="Bank Journal", check_company=True,
        domain=[('type', '=', 'bank')])
    format_id = fields.Many2one(
        'pos.transfer.bank.format', string="Bank Message Format",
        check_company=True, ondelete='restrict')
    last_digits = fields.Char(string="Last Account Digits", required=True)
    auto_limit = fields.Monetary(
        string="Automatic Limit",
        help="Largest amount accepted without the owner. 0 means never.")
    window_minutes = fields.Integer(string="Time Window (minutes)", default=30)
    silent_minutes = fields.Integer(string="Phone Silent After (minutes)", default=15)
    # No user group reads or writes the hashes; the code uses sudo.
    secret_hash = fields.Char(groups='base.group_system', copy=False)
    alive_hash = fields.Char(groups='base.group_system', copy=False)
    last_seen = fields.Datetime(readonly=True, copy=False)
    last_error = fields.Char(readonly=True, copy=False)
    rate_count = fields.Integer(readonly=True, copy=False)
    rate_minute = fields.Datetime(readonly=True, copy=False)
    manual_count = fields.Integer(readonly=True, copy=False)

    @api.constrains('auto_limit', 'window_minutes', 'silent_minutes')
    def _check_limits(self):
        for account in self:
            if (account.auto_limit < 0 or account.window_minutes <= 0
                    or account.silent_minutes <= 0):
                raise ValidationError(self.env._(
                    "The limit cannot be negative and the times must be positive."))

    # Access rules only look at the record before a write, not at its new company.
    def write(self, vals):
        if ('company_id' in vals and not self.env.su
                and vals['company_id'] not in self.env.companies.ids):
            raise AccessError(self.env._("Choose one of your companies."))
        return super().write(vals)

    def action_new_secret(self):
        """Replace both phone tokens and show them this one time."""
        self.ensure_one()
        self.check_access('write')
        secret, alive = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        self.sudo().write({'secret_hash': _hash(secret), 'alive_hash': _hash(alive)})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': self.env._("Copy these now, they are not shown again"),
                'message': self.env._(
                    "Secret: %(secret)s - Heartbeat token: %(alive)s",
                    secret=secret, alive=alive),
                'type': 'warning',
                'sticky': True,
            },
        }

    def _check_secret(self, secret):
        return self._check_token('secret_hash', secret)

    def _check_alive(self, token):
        return self._check_token('alive_hash', token)

    def _check_token(self, field, token):
        self.ensure_one()
        stored = self.sudo()[field]
        return bool(stored and token) and hmac.compare_digest(stored, _hash(token))
