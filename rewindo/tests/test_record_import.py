import csv
import io
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger

from ..models import base_import
from ..models.recorder import ATTR, Recorder, snapshot
from ..models.rules import is_secret_field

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


@tagged("post_install", "-at_install")
class TestRecordImport(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partners = cls.env["res.partner"].create(
            [{"name": f"RW partner {i}", "city": "Old town"} for i in range(4)]
        )

    def changes(self):
        return self.env["rewindo.change"].search([])

    def one_change(self):
        change = self.changes()
        self.assertEqual(len(change), 1)
        return change

    def line(self, change, record):
        return change.line_ids.filtered(lambda line: line.res_id == record.id)

    def test_updated_and_created(self):
        partner = self.partners[0]
        result = do_import(
            self.env,
            "res.partner",
            [".id", "name", "city"],
            [[partner.id, partner.name, "New town"], ["", "RW new", "Else"]],
        )
        self.assertEqual(len(result["ids"]), 2, result["messages"])
        created = self.env["res.partner"].browse(result["ids"]) - partner
        change = self.one_change()
        self.assertEqual(change.user_id, self.env.user)
        self.assertEqual(change.company_id, self.env.company)
        self.assertEqual(change.model_name, "res.partner")
        self.assertEqual(change.file_name, "test.csv")
        self.assertEqual((change.updated_count, change.created_count), (1, 1))
        line = self.line(change, partner)
        self.assertFalse(line.created)
        # the unchanged name is not kept
        self.assertEqual(line.old, {"city": "Old town"})
        self.assertEqual(line.new, {"city": "New town"})
        line = self.line(change, created)
        self.assertTrue(line.created)
        self.assertEqual(line.recorded_write_date, created.write_date)

    def test_relations_boolean_and_translation(self):
        tags = self.env["res.partner.category"].create(
            [{"name": "RW tag a"}, {"name": "RW tag b"}]
        )
        france, egypt = self.env.ref("base.fr"), self.env.ref("base.eg")
        partner = self.partners[0]
        partner.write({"country_id": france.id, "category_id": tags[0].ids})
        do_import(
            self.env,
            "res.partner",
            [".id", "country_id/.id", "category_id/.id", "employee"],
            [[partner.id, egypt.id, tags[1].id, "1"]],
        )
        line = self.one_change().line_ids
        self.assertEqual(
            line.old,
            {"country_id": france.id, "category_id": tags[0].ids, "employee": False},
        )
        self.assertEqual(
            line.new,
            {"country_id": egypt.id, "category_id": tags[1].ids, "employee": True},
        )

        self.env["res.lang"]._activate_lang("fr_FR")
        tags[0].with_context(lang="fr_FR").name = "Etiquette"
        env = self.env(context={"lang": "fr_FR"})
        do_import(
            env, "res.partner.category", [".id", "name"], [[tags[0].id, "Autre"]]
        )
        line = self.changes()[0].line_ids
        self.assertEqual(line.old["name"], {"en_US": "RW tag a", "fr_FR": "Etiquette"})
        self.assertEqual(line.new["name"], {"en_US": "RW tag a", "fr_FR": "Autre"})

    def test_date(self):
        currency = self.env.ref("base.EUR")
        rate = self.env["res.currency.rate"].create(
            {"currency_id": currency.id, "name": "2001-02-03", "rate": 2}
        )
        do_import(
            self.env, "res.currency.rate", [".id", "name"], [[rate.id, "2001-02-04"]]
        )
        line = self.one_change().line_ids
        self.assertEqual(line.old, {"name": "2001-02-03"})
        self.assertEqual(line.new, {"name": "2001-02-04"})

    def test_computed_field_with_inverse(self):
        company = self.env["res.company"].create(
            {"name": "RW company", "street": "Old street"}
        )
        do_import(
            self.env, "res.company", [".id", "street"], [[company.id, "New street"]]
        )
        change = self.one_change()
        self.assertEqual(change.line_ids.old, {"street": "Old street"})
        self.assertEqual(change.line_ids.new, {"street": "New street"})
        # the inverse writes the company's partner: only counted
        self.assertGreaterEqual(change.side_effects["res.partner"]["write"], 1)

    def _import_with_sudo_ref(self, field_group):
        """Import the city while the code also writes `ref` in sudo."""
        Partner = self.env.registry["res.partner"]
        self.patch(Partner._fields["ref"], "groups", field_group)
        original = Partner.write

        def write(records, vals):
            if "city" in vals:
                original(records.sudo(), {"ref": "RW ref"})
            return original(records, vals)

        self.patch(Partner, "write", write)
        user = new_test_user(
            self.env,
            "rw_groups",
            groups="base.group_user,base.group_partner_manager",
        )
        partner = self.partners[0]
        do_import(
            self.env(user=user),
            "res.partner",
            [".id", "city"],
            [[partner.id, "New town"]],
        )
        self.assertEqual(partner.ref, "RW ref")
        return self.one_change()

    def test_field_with_groups_of_the_user(self):
        change = self._import_with_sudo_ref("base.group_partner_manager")
        self.assertEqual(change.line_ids.new["ref"], "RW ref")
        self.assertNotIn("ref", change.skipped_fields or [])

    def test_field_with_other_groups(self):
        change = self._import_with_sudo_ref("base.group_system")
        self.assertEqual(change.line_ids.new, {"city": "New town"})
        self.assertIn("ref", change.skipped_fields)

    def test_dryrun(self):
        do_import(
            self.env,
            "res.partner",
            [".id", "city"],
            [[self.partners[0].id, "New town"]],
            dryrun=True,
        )
        self.assertFalse(self.changes())

    def test_failed_import(self):
        with mute_logger("odoo.sql_db"):
            result = do_import(
                self.env,
                "res.partner",
                [".id", "city", "country_id/.id"],
                [
                    [self.partners[0].id, "New town", self.env.ref("base.fr").id],
                    [self.partners[1].id, "New town", 999999],
                ],
            )
        self.assertFalse(result.get("ids"))
        self.assertFalse(self.changes())
        self.assertFalse(hasattr(self.env.cr, ATTR))

    def test_exception(self):
        Partner = self.env.registry["res.partner"]
        original = Partner.load

        def load(records, fields, data):
            original(records, fields, data)
            raise RuntimeError("boom")

        self.patch(Partner, "load", load)
        with self.assertRaises(RuntimeError):
            do_import(
                self.env,
                "res.partner",
                [".id", "city"],
                [[self.partners[0].id, "New town"]],
            )
        self.assertFalse(self.changes())
        self.assertFalse(hasattr(self.env.cr, ATTR))

    def test_pending_precommit_callback(self):
        # the first savepoint runs it and empties cr.precommit.data
        self.env.cr.precommit.add(lambda: None)
        do_import(
            self.env,
            "res.partner",
            [".id", "city"],
            [[self.partners[0].id, "New town"]],
        )
        self.assertEqual(self.one_change().updated_count, 1)

    def _batches(self, columns, rows, size):
        wizard = make_import(self.env, "res.partner", columns, rows)
        ids = []
        for skip in range(0, len(rows), size):
            options = dict(OPTIONS, limit=size, skip=skip)
            result = wizard.execute_import(columns, columns, options)
            self.assertTrue(result["ids"], result["messages"])
            ids += result["ids"]
        return self.env["res.partner"].browse(ids)

    def test_batches_give_one_change(self):
        rows = [[partner.id, "New town"] for partner in self.partners]
        self._batches([".id", "city"], rows, 2)
        change = self.one_change()
        self.assertEqual((change.updated_count, change.created_count), (4, 0))
        self.assertEqual(len(change.line_ids), 4)

    def test_same_record_in_two_batches(self):
        first, second = self.partners[:2]
        self._batches(
            [".id", "city"],
            [
                [first.id, "Middle"],
                [second.id, "Middle"],
                [first.id, "Last"],
                [second.id, "Old town"],
            ],
            2,
        )
        change = self.one_change()
        # the second partner is back to its old value: nothing to undo
        self.assertEqual(change.updated_count, 1)
        self.assertEqual(change.line_ids.res_id, first.id)
        self.assertEqual(change.line_ids.old, {"city": "Old town"})
        self.assertEqual(change.line_ids.new, {"city": "Last"})

    def test_created_then_updated_in_a_later_batch(self):
        records = self._batches(
            ["id", "name", "city"],
            [["rw_one", "RW one", "First"], ["rw_one", "RW one", "Second"]],
            1,
        )
        change = self.one_change()
        self.assertEqual((change.updated_count, change.created_count), (0, 1))
        self.assertTrue(change.line_ids.created)
        self.assertEqual(change.line_ids.res_id, records[0].id)
        self.assertEqual(change.line_ids.recorded_write_date, records[0].write_date)

    def test_inherited_field(self):
        user = new_test_user(self.env, "rw_inherit", name="RW before")
        with patch.object(base_import, "is_excluded_model", return_value=False):
            result = do_import(
                self.env, "res.users", [".id", "name"], [[user.id, "RW after"]]
            )
        self.assertTrue(result["ids"], result["messages"])
        line = self.one_change().line_ids
        self.assertEqual(line.res_id, user.id)
        self.assertEqual(line.old, {"name": "RW before"})
        self.assertEqual(line.new, {"name": "RW after"})

    def test_inherited_translated_field(self):
        self.env["res.lang"]._activate_lang("fr_FR")
        cron = self.env["ir.cron"].create(
            {
                "name": "RW job",
                "model_id": self.env["ir.model"]._get("res.partner").id,
                "state": "code",
                "code": "",
            }
        )
        cron.with_context(lang="fr_FR").name = "RW tache"
        self.assertEqual(
            snapshot(cron.with_context(lang="fr_FR"), "name"),
            {"en_US": "RW job", "fr_FR": "RW tache"},
        )

    def _restrict_read(self, model, domain):
        # PORT: a global ir.rule here, an ir.access restriction on 20.0
        self.env["ir.rule"].create(
            {
                "name": "RW restriction",
                "model_id": self.env["ir.model"]._get(model).id,
                "domain_force": domain,
                "perm_read": True,
                "perm_write": False,
                "perm_create": False,
                "perm_unlink": False,
            }
        )
        return new_test_user(
            self.env,
            "rw_restricted",
            groups="base.group_user,base.group_partner_manager",
        )

    def _import_as(self, user, columns, rows, recorded=True, model="res.partner"):
        env = self.env(user=user)
        self.env.flush_all()
        self.env.invalidate_all()
        with patch.object(
            base_import, "is_excluded_model", return_value=not recorded
        ):
            result = do_import(env, model, columns, rows)
        self.assertTrue(result["ids"], result["messages"])
        return self.env[model].browse(result["ids"])

    def test_records_hidden_by_the_import(self):
        # PORT: partner categories here, 20.0 uses partners: on this version
        # res.partner.write() refuses to hide a partner from the writer
        model = "res.partner.category"
        user = self._restrict_read(model, "[('color', '!=', 9)]")
        columns = [".id", "name", "color"]
        control, tag = self.env[model].create(
            [{"name": "RW control", "color": 1}, {"name": "RW tag", "color": 1}]
        )

        def rows(record):
            return [
                [record.id, f"{record.name} x", 9],
                ["", f"{record.name} born hidden", 9],
            ]

        # Odoo itself accepts this import
        self._import_as(user, columns, rows(control), recorded=False, model=model)
        self.assertFalse(self.changes())
        imported = self._import_as(user, columns, rows(tag), model=model)
        with self.assertRaises(AccessError):
            tag.with_user(user).read(["color"])
        change = self.one_change()
        line = self.line(change, tag)
        self.assertEqual(line.old, {"name": {"en_US": "RW tag"}, "color": 1})
        self.assertEqual(line.new, {"name": {"en_US": "RW tag x"}, "color": 9})
        line = self.line(change, imported - tag)
        self.assertTrue(line.created)
        self.assertTrue(line.recorded_write_date)

    def test_translated_value_hidden_by_the_import(self):
        user = self._restrict_read(
            "res.partner.category", "[('name', '!=', 'RW hidden')]"
        )
        control, tag = self.env["res.partner.category"].create(
            [{"name": "RW control"}, {"name": "RW tag"}]
        )
        env = self.env(user=user)
        for record, recorded in ((control, False), (tag, True)):
            self.env.flush_all()
            self.env.invalidate_all()
            with patch.object(
                base_import, "is_excluded_model", return_value=not recorded
            ):
                result = do_import(
                    env,
                    "res.partner.category",
                    [".id", "name"],
                    [[record.id, "RW hidden"]],
                )
            self.assertEqual(result["ids"], record.ids, result["messages"])
        line = self.one_change().line_ids
        self.assertEqual(line.old, {"name": {"en_US": "RW tag"}})
        self.assertEqual(line.new, {"name": {"en_US": "RW hidden"}})

    def test_linked_records_the_user_cannot_see(self):
        hidden, seen, other = self.env["res.partner.category"].create(
            [{"name": "RW hidden"}, {"name": "RW seen"}, {"name": "RW other"}]
        )
        user = self._restrict_read(
            "res.partner.category", "[('name', '!=', 'RW hidden')]"
        )
        partner = self.partners[0]
        partner.category_id = hidden + seen
        self._import_as(user, [".id", "category_id/.id"], [[partner.id, other.id]])
        line = self.one_change().line_ids
        # PORT: drop the user's filtered view, the cache is shared on this version
        partner.invalidate_recordset(["category_id"])
        self.assertEqual(line.old["category_id"], sorted((hidden + seen).ids))
        self.assertEqual(line.new["category_id"], sorted(partner.category_id.ids))
        # recording must not let the user's import remove the link they cannot see
        self.assertIn(hidden, partner.category_id)

    # PORT: only for this version, where the user and sudo share the x2many cache
    def test_linked_records_with_a_shared_cache(self):
        hidden, seen, other = self.env["res.partner.category"].create(
            [{"name": "RW hidden"}, {"name": "RW seen"}, {"name": "RW other"}]
        )
        user = self._restrict_read(
            "res.partner.category", "[('name', '!=', 'RW hidden')]"
        )
        partner = self.partners[0]
        for user_read_first in (True, False):
            partner.category_id = hidden + seen
            self.env.flush_all()
            self.env.invalidate_all()
            as_user = partner.with_user(user)
            if user_read_first:
                self.assertEqual(as_user.category_id.ids, seen.ids)
            recorder = Recorder(user, "res.partner")
            setattr(self.env.cr, ATTR, recorder)
            try:
                as_user.write({"category_id": [(6, 0, other.ids)]})
            finally:
                delattr(self.env.cr, ATTR)
            self.env.flush_all()
            self.env.invalidate_all()
            self.assertEqual(
                recorder.old[partner.id]["category_id"], sorted((hidden + seen).ids)
            )
            self.assertEqual(partner.category_id, hidden + other)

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
        self.assertFalse(self.changes())

    def test_normal_write_is_not_recorded(self):
        self.partners.write({"city": "New town"})
        self.env["res.partner"].create({"name": "RW other"})
        self.assertFalse(self.changes())


@tagged("post_install", "-at_install")
class TestChangeAccess(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.other_company = cls.env["res.company"].create({"name": "RW company B"})
        groups = "base.group_user,base.group_partner_manager"
        cls.user_a = new_test_user(cls.env, "rw_a", groups=groups)
        cls.user_b = new_test_user(cls.env, "rw_b", groups=groups)
        cls.user_a.company_ids |= cls.other_company
        partner = cls.env["res.partner"].create({"name": "RW access"})
        do_import(
            cls.env(user=cls.user_a),
            "res.partner",
            [".id", "city"],
            [[partner.id, "New town"]],
        )
        cls.change = cls.env["rewindo.change"].search([])

    def visible(self, user, companies=None):
        env = self.env(user=user)
        if companies:
            env = env(context={"allowed_company_ids": companies.ids})
        return env["rewindo.change"].search([])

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
