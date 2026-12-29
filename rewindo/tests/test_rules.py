from odoo.tests import TransactionCase, new_test_user, tagged

from ..models.rules import is_secret_field
from .common import do_import, search_changes


@tagged("post_install", "-at_install")
class TestRules(TransactionCase):
    def test_secret_names(self):
        for name in (
            "password",
            "new_PassWord",
            "passphrase",
            "client_secret",
            "access_token",
            "credential_ids",
            "api_key",
            "apikey",
            "private_key",
            "privatekey",
            "key",
            "key_hash",
            "card_pin",
            "cvc",
            "card_cvv",
        ):
            self.assertTrue(is_secret_field(name), name)
        for name in ("keyword", "monkey", "shipping", "pinned", "name"):
            self.assertFalse(is_secret_field(name), name)

    def test_excluded_models(self):
        user = new_test_user(self.env, "rw_target")
        result = do_import(
            self.env, "res.users", [".id", "name"], [[user.id, "RW renamed"]]
        )
        self.assertTrue(result["ids"], result["messages"])
        result = do_import(
            self.env, "ir.config_parameter", ["key", "value"], [["rw.test", "1"]]
        )
        self.assertTrue(result["ids"], result["messages"])
        self.assertFalse(search_changes(self.env))
