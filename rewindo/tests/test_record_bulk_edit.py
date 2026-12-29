"""Bulk edits recorded where the web client enters the server."""

from contextlib import contextmanager
from unittest.mock import patch

from odoo.tests import new_test_user, tagged
from odoo.tests.common import JsonRpcException
from odoo.tools import mute_logger

from ..models.recorder import Recorder
from .common import OrdinaryUserCase, search_changes

SPECIFICATION = {"display_name": {}}


@tagged("post_install", "-at_install")
class TestRecordBulkEdit(OrdinaryUserCase):
    def setUp(self):
        super().setUp()
        self.partners = self.env["res.partner"].create(
            [{"name": f"RW bulk {i}", "city": "Old town"} for i in range(3)]
        )
        self.authenticate(self.user.login, self.user.login)

    def call(self, method, *args, model="res.partner", context=None):
        return self.make_jsonrpc_request(
            f"/web/dataset/call_kw/{model}/{method}",
            {
                "model": model,
                "method": method,
                "args": list(args),
                "kwargs": {"context": context} if context else {},
            },
        )

    def web_save(self, records, vals, **kwargs):
        return self.call("web_save", records.ids, vals, SPECIFICATION, **kwargs)

    def values(self, change):
        return {line.res_id: (line.old, line.new) for line in change.line_ids}

    def city(self, old, new):
        return ({"city": old}, {"city": new})

    def test_web_save(self):
        first, second, unchanged = self.partners
        unchanged.city = "New town"
        self.web_save(self.partners, {"city": "New town"})
        self.assertEqual(self.partners.mapped("city"), ["New town"] * 3)
        change = self.one_change("edit")
        self.assertEqual((change.updated_count, change.created_count), (2, 0))
        self.assertFalse(change.import_ref)
        self.assertFalse(change.file_name)
        expected = self.city("Old town", "New town")
        self.assertEqual(self.values(change), {first.id: expected, second.id: expected})

    def test_web_save_multi(self):
        partners = self.partners[:2]
        self.call(
            "web_save_multi",
            partners.ids,
            [{"city": "North"}, {"city": "South"}],
            SPECIFICATION,
        )
        self.assertEqual(
            self.values(self.one_change("edit")),
            {
                partners[0].id: self.city("Old town", "North"),
                partners[1].id: self.city("Old town", "South"),
            },
        )

    def test_write(self):
        self.call("write", self.partners.ids, {"city": "New town"})
        change = self.one_change("edit")
        self.assertEqual(change.updated_count, 3)
        self.assertEqual(
            list(self.values(change).values()),
            [self.city("Old town", "New town")] * 3,
        )

    # PORT: only for this version, where the user and sudo share the x2many cache
    def test_bulk_edit_of_hidden_links(self):
        hidden, seen, other = self.env["res.partner.category"].create(
            [{"name": "RW hidden"}, {"name": "RW seen"}, {"name": "RW other"}]
        )
        self.env["ir.rule"].create(
            {
                "name": "RW restriction",
                "model_id": self.env["ir.model"]._get("res.partner.category").id,
                "domain_force": "[('name', '!=', 'RW hidden')]",
                "perm_write": False,
                "perm_create": False,
                "perm_unlink": False,
            }
        )
        self.partners.category_id = hidden + seen
        self.web_save(self.partners, {"category_id": [(6, 0, other.ids)]})
        self.env.invalidate_all()
        self.assertEqual(
            list(self.values(self.one_change("edit")).values()),
            [
                (
                    {"category_id": sorted((hidden + seen).ids)},
                    {"category_id": sorted((hidden + other).ids)},
                )
            ]
            * 3,
        )
        for partner in self.partners:
            self.assertEqual(partner.category_id, hidden + other)

    def test_archive_and_unarchive(self):
        for method, kind, old in (
            ("action_archive", "archive", True),
            ("action_unarchive", "unarchive", False),
        ):
            self.call(method, self.partners.ids)
            self.assertEqual(self.partners.mapped("active"), [not old] * 3)
            change = search_changes(self.env)[0]  # newest first
            self.assertEqual((change.kind, change.updated_count), (kind, 3))
            self.assertEqual(
                list(self.values(change).values()),
                [({"active": old}, {"active": not old})] * 3,
            )
        self.assertEqual(len(search_changes(self.env)), 2)

    def test_single_record(self):
        partner = self.partners[0]
        self.web_save(partner, {"city": "New town"})
        self.assertEqual(partner.city, "New town")
        self.assertFalse(search_changes(self.env))

    def test_create(self):
        self.web_save(self.env["res.partner"], {"name": "RW new"})
        self.assertTrue(self.env["res.partner"].search([("name", "=", "RW new")]))
        self.assertFalse(search_changes(self.env))

    def test_writes_made_by_odoo(self):
        company, *contacts = self.partners
        for contact in contacts:
            contact.parent_id = company
        # saving one record: Odoo itself then writes the address of its contacts
        self.web_save(company, {"city": "New town"})
        self.assertEqual(self.partners.mapped("city"), ["New town"] * 3)
        self.assertFalse(search_changes(self.env))

    def test_excluded_model(self):
        groups = self.env["res.groups"].create(
            [{"name": "RW group a"}, {"name": "RW group b"}]
        )
        admin = new_test_user(self.env, "rw_admin", groups="base.group_system")
        self.authenticate(admin.login, admin.login)
        self.web_save(groups, {"comment": "RW note"}, model="res.groups")
        self.assertEqual(groups.mapped("comment"), ["RW note"] * 2)
        self.assertFalse(search_changes(self.env))

    @contextmanager
    def assertRefused(self, error):
        """The call fails with `error` and nothing is saved."""
        spy = patch.object(Recorder, "save", autospec=True, side_effect=Recorder.save)
        with spy as save, mute_logger("odoo.http"):
            with self.assertRaisesRegex(JsonRpcException, error):
                yield
        save.assert_not_called()
        self.env.invalidate_all()
        self.assertEqual(self.partners.mapped("city"), ["Old town"] * 3)
        self.assertFalse(search_changes(self.env))

    def test_refused_by_access_rights(self):
        self.partners[1].ref = "RW locked"
        self.lock_contacts("RW locked")
        with self.assertRefused("AccessError"):
            self.web_save(self.partners, {"city": "New town"})

    def test_refused_by_constraint_after_a_first_write(self):
        partners = self.partners[:2]
        with self.assertRefused("ValidationError"):
            self.call(
                "web_save_multi",
                partners.ids,
                [{"city": "New town"}, {"parent_id": partners[1].id}],
                SPECIFICATION,
            )

    def test_company_of_the_call(self):
        company = self.env["res.company"].create({"name": "RW company B"})
        self.user.company_ids |= company
        context = {"allowed_company_ids": [company.id, self.user.company_id.id]}
        self.web_save(self.partners, {"city": "New town"}, context=context)
        change = search_changes(self.env(context=context))
        self.assertEqual(change.company_id, company)
