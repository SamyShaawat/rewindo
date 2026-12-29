from contextlib import nullcontext

from odoo.tests import TransactionCase, tagged

from ..models.recorder import recording
from .common import search_changes


@tagged("post_install", "-at_install")
class TestRecorder(TransactionCase):
    def _write(self, records, vals, recorded=True, one_by_one=False):
        context = recording(self.env, records._name) if recorded else nullcontext()
        with context as rec:
            if one_by_one:
                for res_id in records.ids:
                    records.browse(res_id).write(vals)
            else:
                records.write(vals)
            if recorded:
                rec.save("edit")

    def _queries(self, records, vals, recorded, one_by_one):
        self.env.flush_all()
        self.env.invalidate_all()
        start = self.cr.sql_log_count
        self._write(records, vals, recorded, one_by_one)
        self.env.flush_all()
        return self.cr.sql_log_count - start

    def _extra_queries(self, make_records, vals, size, one_by_one=False):
        """What recording adds to the same write of `size` records."""
        plain = self._queries(make_records(size), vals, False, one_by_one)
        recorded = self._queries(make_records(size), vals, True, one_by_one)
        change = search_changes(self.env)[0]
        self.assertEqual(change.updated_count, size)
        return recorded - plain

    def assertCostDoesNotGrow(self, make_records, vals):
        self._extra_queries(make_records, vals, 3)  # fills the registry caches
        few = self._extra_queries(make_records, vals, 3)
        many = self._extra_queries(make_records, vals, 30)
        self.assertEqual(many, few)

    def test_cost_of_a_translated_field(self):
        self.assertCostDoesNotGrow(self._categories, {"name": "RW renamed"})

    def test_cost_of_a_many2many_field(self):
        old, new = self.env["res.partner.category"].create(
            [{"name": "RW old tag"}, {"name": "RW new tag"}]
        )

        def contacts(size):
            return self.env["res.partner"].create(
                [
                    {"name": f"RW cost {i}", "category_id": old.ids}
                    for i in range(size)
                ]
            )

        self.assertCostDoesNotGrow(contacts, {"category_id": new.ids})

    def _categories(self, size):
        return self.env["res.partner.category"].create(
            [{"name": f"RW cost {i}"} for i in range(size)]
        )

    def test_cost_of_one_write_per_record(self):
        """What an import does: each write reads its old value, nothing after it."""
        args = (self._categories, {"name": "RW renamed"})
        self._extra_queries(*args, 3, one_by_one=True)  # fills the registry caches
        few = self._extra_queries(*args, 3, one_by_one=True)
        many = self._extra_queries(*args, 30, one_by_one=True)
        self.assertEqual(many - few, 30 - 3)

    def test_written_then_deleted(self):
        kept, deleted = self.env["res.partner.category"].create(
            [{"name": "RW kept"}, {"name": "RW deleted"}]
        )
        with recording(self.env, "res.partner.category") as rec:
            (kept + deleted).write({"name": "RW first"})
            # the old values are already known: nothing left to read
            (kept + deleted).write({"name": "RW last"})
            deleted.unlink()
            rec.save("edit")
        line = search_changes(self.env).line_ids
        self.assertEqual(line.res_id, kept.id)
        self.assertEqual(line.old, {"name": {"en_US": "RW kept"}})
        self.assertEqual(line.new, {"name": {"en_US": "RW last"}})

    def _barcode_partners(self, other):
        """Two contacts with a barcode of their own in each of the two companies."""
        partners = self.env["res.partner"].create(
            [
                {"name": f"RW barcode {i}", "barcode": f"RW-A{i}", "city": "Old town"}
                for i in range(2)
            ]
        )
        for i, partner in enumerate(partners):
            partner.with_company(other).barcode = f"RW-B{i}"
        return partners

    def test_company_dependent_field_written_for_another_company(self):
        other = self.env["res.company"].create({"name": "RW company B"})
        both, other_only = partners = self._barcode_partners(other)
        with recording(self.env, "res.partner") as rec:
            partners[0].with_company(other).barcode = "RW-B0 new"
            other_only.with_company(other).write(
                {"barcode": "RW-B1 new", "city": "New town"}
            )
            both.write({"barcode": "RW-A0 new"})
            rec.save("edit")
        change = search_changes(self.env)
        self.assertEqual(change.skipped_fields, ["barcode"])
        self.assertEqual(
            {line.res_id: (line.old, line.new) for line in change.line_ids},
            {
                both.id: ({"barcode": "RW-A0"}, {"barcode": "RW-A0 new"}),
                other_only.id: ({"city": "Old town"}, {"city": "New town"}),
            },
        )

    def test_company_dependent_field_written_in_one_company(self):
        other = self.env["res.company"].create({"name": "RW company B"})
        partner = self._barcode_partners(other)[0]
        with recording(self.env, "res.partner") as rec:
            partner.barcode = "RW-A0 new"
            rec.save("edit")
        change = search_changes(self.env)
        self.assertFalse(change.skipped_fields)
        self.assertEqual(change.line_ids.old, {"barcode": "RW-A0"})
        self.assertEqual(change.line_ids.new, {"barcode": "RW-A0 new"})
