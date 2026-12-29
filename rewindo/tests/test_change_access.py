from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged

from .common import PARTNER_MANAGER_GROUPS, do_import, search_changes


@tagged("post_install", "-at_install")
class TestChangeAccess(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.other_company = cls.env["res.company"].create({"name": "RW company B"})
        cls.user_a = new_test_user(cls.env, "rw_a", groups=PARTNER_MANAGER_GROUPS)
        cls.user_b = new_test_user(cls.env, "rw_b", groups=PARTNER_MANAGER_GROUPS)
        cls.user_a.company_ids |= cls.other_company
        partner = cls.env["res.partner"].create({"name": "RW access"})
        do_import(
            cls.env(user=cls.user_a),
            "res.partner",
            [".id", "city"],
            [[partner.id, "New town"]],
        )
        cls.change = search_changes(cls.env)

    def visible(self, user, companies=None):
        env = self.env(user=user)
        if companies:
            env = env(context={"allowed_company_ids": companies.ids})
        return search_changes(env)

    def test_only_own_changes_of_allowed_companies(self):
        self.assertEqual(len(self.change), 1)
        self.assertEqual(self.visible(self.user_a), self.change)
        self.assertFalse(self.visible(self.user_b))
        self.assertFalse(self.visible(self.user_a, self.other_company))
        with self.assertRaises(AccessError):
            self.change.with_user(self.user_b).read(["model_name"])

    def test_no_direct_access_to_lines(self):
        for user in (self.user_a, self.env.ref("base.user_admin")):
            with self.assertRaises(AccessError):
                self.env(user=user)["rewindo.change.line"].search([])
            with self.assertRaises(AccessError):
                self.change.line_ids.with_user(user).read(["old"])

    def test_no_create_write_unlink(self):
        change = self.change.with_user(self.user_a)
        with self.assertRaises(AccessError):
            change.write({"model_name": "res.country"})
        with self.assertRaises(AccessError):
            change.unlink()
        with self.assertRaises(AccessError):
            change.create(
                {
                    "user_id": self.user_a.id,
                    "company_id": self.company.id,
                    "kind": "import",
                    "model_name": "res.partner",
                }
            )
