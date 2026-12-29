import csv
import io

from odoo.tests import HttpCase, new_test_user

PARTNER_MANAGER_GROUPS = "base.group_user,base.group_partner_manager"

CONTACTS_URL = "/odoo/action-base.action_partner_form?view_type=list"

OPTIONS = {
    "quoting": '"',
    "separator": ",",
    "has_headers": True,
    "encoding": "utf-8",
    "float_thousand_separator": ",",
    "float_decimal_separator": ".",
    "date_format": "%Y-%m-%d",
    "datetime_format": "%Y-%m-%d %H:%M:%S",
}


def make_import(env, model, columns, rows):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(columns)
    writer.writerows(rows)
    return env["base_import.import"].create(
        {
            "res_model": model,
            # PORT: raw bytes here, 20.0 takes a BinaryBytes
            "file": out.getvalue().encode(),
            "file_type": "text/csv",
            "file_name": "test.csv",
        }
    )


def do_import(env, model, columns, rows, dryrun=False):
    wizard = make_import(env, model, columns, rows)
    return wizard.execute_import(columns, columns, dict(OPTIONS), dryrun=dryrun)


def search_changes(env):
    return env["rewindo.change"].search([])


class OrdinaryUserCase(HttpCase):
    """Calls and tours made by an ordinary user."""

    def setUp(self):
        super().setUp()
        # new_test_user() makes the password equal to the login
        self.user = new_test_user(self.env, "rw_user", groups=PARTNER_MANAGER_GROUPS)

    def tour(self, name):
        self.start_tour(CONTACTS_URL, name, login=self.user.login)

    def one_change(self, kind, model="res.partner"):
        change = search_changes(self.env)
        self.assertEqual(len(change), 1)
        self.assertEqual(change.user_id, self.user)
        self.assertEqual(change.kind, kind)
        self.assertEqual(change.model_name, model)
        return change

    def lock_contacts(self, ref):
        """Make Odoo refuse to write the contacts with this reference."""
        # PORT: a global ir.rule here, an ir.access restriction on 20.0
        self.env["ir.rule"].create(
            {
                "name": "RW lock",
                "model_id": self.env["ir.model"]._get("res.partner").id,
                "domain_force": f"[('ref', '!=', {ref!r})]",
                "perm_read": False,
                "perm_write": True,
                "perm_create": False,
                "perm_unlink": False,
            }
        )
