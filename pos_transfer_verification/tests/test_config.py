import re

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon

# PORT: 20.0 calls this field payment_provider.
PROVIDER = 'use_payment_terminal'


@tagged('post_install', '-at_install')
class TestConfig(AccountTestInvoicingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # PORT: 20.0 lists only our groups here; 18.0's POS user group does not
        # make a test user internal, as every real till or owner account is.
        owner = 'base.group_user,pos_transfer_verification.group_transfer_owner'
        manager = 'point_of_sale.group_pos_manager'
        cls.owner = new_test_user(cls.env, 'ptv_owner', groups=owner)
        cls.cashier = new_test_user(
            cls.env, 'ptv_cashier',
            groups='base.group_user,point_of_sale.group_pos_user')
        cls.admin = new_test_user(cls.env, 'ptv_admin', groups=f'{manager},{owner}')
        company_b = cls.setup_other_company()['company']
        cls.owner_b = new_test_user(
            cls.env, 'ptv_owner_b', groups=owner,
            company_id=company_b.id, company_ids=[(6, 0, company_b.ids)])
        cls.bank_format = cls.env['pos.transfer.bank.format'].with_user(
            cls.owner).create({'name': 'Test bank', 'template': '{amount} {account}'})
        cls.builtin = cls.env['pos.transfer.bank.format'].sudo().create({
            'name': 'Built-in', 'template': '{amount} {account} {reference}',
            'builtin': True, 'auto_allowed': False,
        })
        cls.account = cls.env['pos.transfer.account'].with_user(cls.owner).create({
            'name': 'Shop account', 'last_digits': '0042',
            'format_id': cls.bank_format.id,
        })

    def _method(self, **vals):
        return self.env['pos.payment.method'].with_user(self.admin).create({
            'name': 'Bank transfer',
            'journal_id': self.company_data['default_journal_bank'].id,
            'type': 'bank',
            'payment_method_type': 'terminal',
            PROVIDER: 'bank_transfer_alert',
            **vals,
        })

    def _new_secrets(self):
        action = self.account.with_user(self.owner).action_new_secret()
        return re.findall(r'[\w-]{43}', action['params']['message'])

    def test_defaults(self):
        self.assertEqual(self.account.auto_limit, 0)
        self.assertEqual(self.account.window_minutes, 30)
        self.assertEqual(self.account.silent_minutes, 15)
        with self.assertRaises(ValidationError):
            self.account.window_minutes = 0

    def test_secret_is_hashed(self):
        secret, alive = self._new_secrets()
        account = self.account.sudo()
        account.invalidate_recordset()
        stored = str(account.read()[0])
        self.assertNotIn(secret, stored)
        self.assertNotIn(alive, stored)
        self.assertTrue(account._check_secret(secret))
        self.assertTrue(account._check_alive(alive))
        self.assertFalse(account._check_secret(alive))
        self.assertFalse(account._check_alive(secret))
        self.assertFalse(account._check_secret(''))
        new_secret, new_alive = self._new_secrets()
        self.assertFalse(account._check_secret(secret))
        self.assertFalse(account._check_alive(alive))
        self.assertTrue(account._check_secret(new_secret))
        self.assertTrue(account._check_alive(new_alive))

    def test_cashier_cannot_configure(self):
        for record, vals in (
            (self.account, {'name': 'x', 'last_digits': '1'}),
            (self.bank_format, {'name': 'x', 'template': '{amount} {account}'}),
        ):
            as_cashier = record.with_user(self.cashier)
            with self.assertRaises(AccessError):
                as_cashier.create(vals)
            with self.assertRaises(AccessError):
                as_cashier.write({'name': 'y'})
            with self.assertRaises(AccessError):
                as_cashier.unlink()
        with self.assertRaises(AccessError):
            self.account.with_user(self.cashier).action_new_secret()
        for user in (self.cashier, self.owner):
            for name in ('secret_hash', 'alive_hash'):
                with self.assertRaises(AccessError):
                    self.account.with_user(user).read([name])

    def test_company_isolation(self):
        with self.assertRaises(AccessError):
            self.account.with_user(self.owner_b).read(['name'])
        with self.assertRaises(AccessError):
            self.account.with_user(self.owner_b).action_new_secret()
        with self.assertRaises(AccessError):
            self.bank_format.with_user(self.owner_b).write({'name': 'y'})
        self.assertEqual(self.builtin.with_user(self.owner_b).name, 'Built-in')
        with self.assertRaises(AccessError):
            self.bank_format.with_user(self.owner_b).create({
                'name': 'shared', 'template': '{amount} {account}',
                'company_id': False})
        with self.assertRaises(AccessError):
            self.bank_format.with_user(self.owner).write({'company_id': False})
        with self.assertRaises(AccessError):
            self.account.with_user(self.owner).write(
                {'company_id': self.owner_b.company_id.id, 'format_id': False})

    def test_method_needs_account(self):
        with self.assertRaises(ValidationError):
            self._method()
        method = self._method(transfer_account_id=self.account.id)
        self.assertEqual(method[PROVIDER], 'bank_transfer_alert')

    def test_method_refuses_other_company_account(self):
        other = self.env['pos.transfer.account'].sudo().create({
            'name': 'Other shop', 'last_digits': '0043',
            'company_id': self.owner_b.company_id.id,
        })
        with self.assertRaises(UserError):
            self._method(transfer_account_id=other.id)
        method = self._method(transfer_account_id=self.account.id)
        with self.assertRaises(UserError):
            method.with_user(self.admin).write({'transfer_account_id': other.id})

    def test_builtin_cannot_be_set_by_rpc(self):
        formats = self.env['pos.transfer.bank.format']
        vals = {'name': 'x', 'template': '{amount} {account}'}
        for user in (self.cashier, self.owner, self.admin):
            with self.assertRaises(AccessError):
                formats.with_user(user).create(dict(vals, builtin=True))
            with self.assertRaises(AccessError):
                formats.with_user(user).with_context(default_builtin=True).create(vals)
            with self.assertRaises(AccessError):
                self.bank_format.with_user(user).write({'builtin': True})
        builtin = self.builtin.with_user(self.owner)
        with self.assertRaises(AccessError):
            builtin.write({'template': '{amount} {account}', 'auto_allowed': True})
        with self.assertRaises(AccessError):
            builtin.unlink()

    def test_template_change_resets_automatic(self):
        bank_format = self.bank_format.with_user(self.owner)
        self.assertFalse(bank_format.has_reference)
        self.assertTrue(bank_format.template_changed_at)
        bank_format.auto_allowed = True
        bank_format.template = '{amount} {account} {reference}'
        self.assertFalse(bank_format.auto_allowed)
        self.assertTrue(bank_format.has_reference)
        with self.assertRaises(ValidationError):
            bank_format.write({'template': '{account} {amount}', 'auto_allowed': True})
        with self.assertRaises(ValidationError):
            bank_format.create({
                'name': 'x', 'template': '{amount} {account}', 'auto_allowed': True})
        with self.assertRaises(AccessError):
            bank_format.write({'template_changed_at': '2000-01-01'})
        # The data file (superuser) sets both on built-ins.
        self.builtin.sudo().write(
            {'template': '{account} {amount}', 'auto_allowed': True})
        self.assertTrue(self.builtin.auto_allowed)

    def test_method_locked_during_open_session(self):
        method = self._method(transfer_account_id=self.account.id)
        other = self.account.with_user(self.owner).copy()
        config = self.env['pos.config'].sudo().create({
            'name': 'Till', 'payment_method_ids': [(6, 0, method.ids)]})
        self.env['pos.session'].sudo().create({'config_id': config.id})
        for vals in (
            {PROVIDER: False},
            {'transfer_account_id': other.id},
            {'payment_method_type': 'none'},
        ):
            with self.assertRaises(UserError):
                method.write(vals)
