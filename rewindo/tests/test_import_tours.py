"""Browser tours of Odoo's import screen (static/tests/tours/import_tours.js)."""

from unittest.mock import patch

from odoo.tests import tagged

from ..models.recorder import Recorder
from .common import CONTACTS_URL, OrdinaryUserCase, search_changes


@tagged("post_install", "-at_install")
class TestImportTours(OrdinaryUserCase):
    def _contacts(self, count):
        """Contacts the tours match by External ID."""
        partners = self.env["res.partner"].create(
            [{"name": f"RW Tour {i}", "city": "Old town"} for i in range(count)]
        )
        self.env["ir.model.data"].create(
            [
                {
                    "module": "__import__",
                    "name": f"rw_tour_{i}",
                    "model": "res.partner",
                    "res_id": partner.id,
                }
                for i, partner in enumerate(partners)
            ]
        )
        return partners

    def _search_partners(self, name):
        return self.env["res.partner"].search([("name", "=like", name)])

    def _one_import(self):
        change = self.one_change("import")
        self.assertEqual(change.file_name, "rw_tour.csv")
        return change

    def test_test_then_import(self):
        partner = self._contacts(1)
        self.tour("rewindo_test_then_import")
        created = self._search_partners("RW Tour New")
        self.assertEqual(len(created), 1)
        change = self._one_import()
        self.assertEqual((change.updated_count, change.created_count), (1, 1))
        line = change.line_ids.filtered(lambda line: not line.created)
        self.assertEqual(line.res_id, partner.id)
        self.assertEqual(line.old, {"city": "Old town"})
        self.assertEqual(line.new, {"city": "New town"})
        self.assertEqual((change.line_ids - line).res_id, created.id)

    def test_test_only(self):
        partner = self._contacts(1)
        self.tour("rewindo_test_only")
        self.assertEqual(partner.city, "Old town")
        self.assertFalse(self._search_partners("RW Tour New"))
        self.assertFalse(search_changes(self.env))

    def test_import_in_batches(self):
        partners = self._contacts(60)
        # the batch size is a debug mode option, which any user can switch on
        spy = patch.object(Recorder, "save", autospec=True, side_effect=Recorder.save)
        with spy as save:
            self.tour("rewindo_import_in_batches", f"{CONTACTS_URL}&debug=1")
        self.assertEqual(save.call_count, 3)
        change = self._one_import()
        self.assertEqual((change.updated_count, change.created_count), (60, 60))
        created = self._search_partners("RW Tour New %")
        self.assertEqual(
            sorted(change.line_ids.mapped("res_id")), sorted((partners + created).ids)
        )

    def test_import_with_error(self):
        partners = self._contacts(2)
        self.tour("rewindo_import_with_error")
        self.assertEqual(partners.mapped("city"), ["Old town", "Old town"])
        self.assertFalse(partners.country_id)
        self.assertFalse(search_changes(self.env))
