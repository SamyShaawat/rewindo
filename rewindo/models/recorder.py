from collections import Counter, defaultdict
from contextlib import contextmanager

from odoo import fields

from .rules import is_excluded_model, is_recordable_field

# An attribute of the cursor: execute_import() and load() open savepoints, which
# empty cr.precommit.data when entered and cr.cache too when rolled back.
_ATTR = "rewindo_recorder"


def current_recorder(cr):
    return getattr(cr, _ATTR, None)


@contextmanager
def recording(env, model_name):
    recorder = Recorder(env.user, model_name)
    setattr(env.cr, _ATTR, recorder)
    try:
        yield recorder
    finally:
        delattr(env.cr, _ATTR)


def snapshot(record, name):
    """Value of one field of one record, JSON-able and writable back."""
    # sudo cannot leak: is_recordable_field() applies the acting user's field groups
    # and nobody can read the lines. Without it, record rules could fail the call.
    record = record.sudo()
    field = record._fields[name]
    if field.inherited:
        # the parent's field holds every language, the related one only the current
        return snapshot(record[field.related.split(".")[0]], name)
    if field.translate is True and field.store:
        value = field._get_stored_translations(record)
        if not value:
            return False
        return {lang: v for lang, v in value.items() if not lang.startswith("_")}
    if field.type == "many2one":
        return record[name].id
    if field.type == "many2many":
        # PORT: 18.0 and 19.0 share this cache between the user and sudo: drop what
        # the user read before, and do not leave hidden records for the write
        record = record.with_prefetch()
        record.invalidate_recordset([name])
        ids = sorted(record.with_context(active_test=False)[name].ids)
        record.invalidate_recordset([name])
        return ids
    value = record[name]
    if field.type == "date":
        return value and fields.Date.to_string(value)
    if field.type == "datetime":
        return value and fields.Datetime.to_string(value)
    if field.type == "reference":
        return value and f"{value._name},{value.id}"
    return value


class Recorder:
    """Collects what one call of the user changes."""

    def __init__(self, user, model_name):
        self.user = user
        self.model_name = model_name
        self.old = defaultdict(dict)  # res_id -> {field: first old value}
        self.new = defaultdict(dict)  # res_id -> {field: last new value}
        self.created = set()
        self.side_effects = defaultdict(Counter)  # model -> write/create counts
        self.skipped = set()

    def count(self, records, operation):
        if not is_excluded_model(records) and not records._name.startswith("mail."):
            self.side_effects[records._name][operation] += len(records)

    def tracked_fields(self, records, vals):
        result = []
        for name in vals:
            field = records._fields.get(name)
            if not field:
                continue
            if is_recordable_field(field, self.user):
                result.append(name)
            else:
                self.skipped.add(name)
        return result

    def save(self, env, kind, import_ref=False, file_name=False):
        """Create the change of this call, or add this batch to its import."""
        env.flush_all()  # pending computations may call write()
        change = env["rewindo.change"].sudo()
        if import_ref:
            change = self._find_change(env, import_ref)
        to_create, updated = self._merge_updated(env, change)
        records = env[self.model_name].browse(sorted(self.created)).exists()
        to_create += self._created_line_vals(records)
        if not change:
            if not to_create and not self.side_effects:
                return
            change = self._create_change(env, kind, import_ref, file_name)
        self._add_totals(change, updated, len(records))
        env["rewindo.change.line"].sudo().create(
            [dict(vals, change_id=change.id) for vals in to_create]
        )

    def _find_change(self, env, import_ref):
        """The change made by an earlier batch of this import."""
        return (
            env["rewindo.change"]
            .sudo()
            .search(
                [
                    ("import_ref", "=", import_ref),
                    ("user_id", "=", env.uid),
                    ("model_name", "=", self.model_name),
                    ("kind", "=", "import"),
                ],
                limit=1,
            )
        )

    def _merge_updated(self, env, change):
        """Update the existing lines of the records this call wrote.

        Return the values of the lines still to create and how much the number of
        updated records changes.
        """
        Model = env[self.model_name]
        touched = [i for i in self.old if i not in self.created]
        lines = {}
        if change:
            domain = [("change_id", "=", change.id), ("res_id", "in", touched)]
            Line = env["rewindo.change.line"].sudo()
            lines = {line.res_id: line for line in Line.search(domain)}
        to_create = []
        updated = 0
        for res_id in touched:
            line = lines.get(res_id)
            if line and line.created:
                record = Model.browse(res_id).exists()
                if record:
                    line.recorded_write_date = self._write_date(record)
                continue
            old, new = self.old[res_id], self.new[res_id]
            if line:
                old = {**old, **line.old}  # the first old value wins
                new = {**line.new, **new}  # the last new value wins
            changed = [f for f in old if f in new and old[f] != new[f]]
            vals = {
                "old": {f: old[f] for f in changed},
                "new": {f: new[f] for f in changed},
            }
            if not changed:
                if line:
                    line.unlink()
                    updated -= 1
            elif line:
                line.write(vals)
            else:
                to_create.append({"res_id": res_id, **vals})
                updated += 1
        return to_create, updated

    def _created_line_vals(self, records):
        return [
            {
                "res_id": record.id,
                "created": True,
                "recorded_write_date": self._write_date(record),
            }
            for record in records
        ]

    @staticmethod
    def _write_date(record):
        return record.sudo().write_date if record._log_access else False

    def _create_change(self, env, kind, import_ref, file_name):
        return (
            env["rewindo.change"]
            .sudo()
            .create(
                {
                    "user_id": env.uid,
                    "company_id": env.company.id,
                    "kind": kind,
                    "model_name": self.model_name,
                    "import_ref": import_ref,
                    "file_name": file_name,
                }
            )
        )

    def _add_totals(self, change, updated, created):
        """Add this call's counts and skipped fields to the change."""
        side_effects = defaultdict(Counter)
        for source in (change.side_effects or {}, self.side_effects):
            for model_name, counts in source.items():
                side_effects[model_name].update(counts)
        change.write(
            {
                "updated_count": change.updated_count + updated,
                "created_count": change.created_count + created,
                "side_effects": dict(side_effects),
                "skipped_fields": sorted(self.skipped | set(change.skipped_fields or [])),
            }
        )
