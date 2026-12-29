import csv
import io

from odoo.tests import HttpCase, new_test_user

# PORT: 18.0 and 19.0 take raw bytes in base_import.import.file, without BinaryBytes
from odoo.tools.binary import BinaryBytes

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
            "file": BinaryBytes(out.getvalue().encode()),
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

    def tour(self, name, url=CONTACTS_URL):
        self.start_tour(url, name, login=self.user.login)

    def one_change(self, kind, model="res.partner"):
        change = search_changes(self.env)
        self.assertEqual(len(change), 1)
        self.assertEqual(change.user_id, self.user)
        self.assertEqual(change.kind, kind)
        self.assertEqual(change.model_name, model)
        return change

    def lock_contacts(self, ref):
        """Make Odoo refuse to write the contacts with this reference."""
        self.env["ir.access"].create(
            {
                "name": "RW lock",
                "model_id": self.env["ir.model"]._get("res.partner").id,
                "operation": "u",
                "domain": f"[('ref', '!=', {ref!r})]",
            }
        )
