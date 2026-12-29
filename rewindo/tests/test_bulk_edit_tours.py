"""Browser tours of bulk edits (static/tests/tours/bulk_edit_tours.js)."""

from odoo.tests import tagged

from .common import OrdinaryUserCase, search_changes


@tagged("post_install", "-at_install")
class TestBulkEditTours(OrdinaryUserCase):
    def setUp(self):
        super().setUp()
        # the tours select the first two, the third must stay as it is
        self.partners = self.env["res.partner"].create(
            [{"name": f"RW Tour {i}", "phone": "555 0000"} for i in range(3)]
        )
        self.selected = self.partners[:2]

    def _assert_change(self, kind, old, new):
        change = self.one_change(kind)
        self.assertEqual((change.updated_count, change.created_count), (2, 0))
        self.assertEqual(
            sorted(change.line_ids.mapped("res_id")), sorted(self.selected.ids)
        )
        for line in change.line_ids:
            self.assertEqual((line.old, line.new), (old, new))

    def test_bulk_edit(self):
        self.tour("rewindo_bulk_edit")
        self.assertEqual(
            self.partners.mapped("phone"), ["555 0100", "555 0100", "555 0000"]
        )
        self._assert_change("edit", {"phone": "555 0000"}, {"phone": "555 0100"})

    def test_bulk_archive(self):
        self.tour("rewindo_bulk_archive")
        self.assertEqual(self.partners.mapped("active"), [False, False, True])
        self._assert_change("archive", {"active": True}, {"active": False})

    def test_bulk_unarchive(self):
        self.selected.active = False
        self.tour("rewindo_bulk_unarchive")
        self.assertEqual(self.partners.mapped("active"), [True, True, True])
        self._assert_change("unarchive", {"active": False}, {"active": True})

    def test_bulk_edit_refused(self):
        self.partners[1].ref = "RW locked"
        self.lock_contacts("RW locked")
        self.tour("rewindo_bulk_edit_refused")
        self.assertEqual(self.partners.mapped("phone"), ["555 0000"] * 3)
        self.assertFalse(search_changes(self.env))
