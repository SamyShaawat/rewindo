from collections import Counter, defaultdict
from contextlib import contextmanager

from odoo import fields
from odoo.tools import SQL

from .rules import is_excluded_model, is_recordable_field

# An attribute of the cursor: execute_import() and load() open savepoints, which
# empty cr.precommit.data when entered and cr.cache too when rolled back.
_ATTR = "rewindo_recorder"


def current_recorder(cr):
    return getattr(cr, _ATTR, None)


@contextmanager
def recording(env, model_name):
    recorder = Recorder(env, model_name)
    setattr(env.cr, _ATTR, recorder)
    try:
        yield recorder
    finally:
        delattr(env.cr, _ATTR)


def snapshots(records, name):
    """{id: value} of one field, the values JSON-able and writable back."""
    # sudo cannot leak: is_recordable_field() applies the acting user's field groups
    # and nobody can read the lines. Without it, record rules could fail the call.
    records = records.sudo()
    field = records._fields[name]
    if field.inherited:
        # the parent's field holds every language, the related one only the current
        parent = field.related.split(".")[0]
        values = snapshots(records.mapped(parent), name)
        return {record.id: values[record[parent].id] for record in records}
    if field.translate is True and field.store:
        return _translations(records, field)
    # PORT: 18.0 and 19.0 must clear the shared many2many cache around this reading
    if field.type == "many2many":
        records = records.with_context(active_test=False)
    return {record.id: _value(record, field) for record in records}


def _translations(records, field):
    """All the languages of a translated field, in one query for all records."""
    if not records:
        return {}
    # not to_flush: it flushes every record, and so undoes the batching of writes
    records.flush_recordset([field.name])
    query = SQL(
        "SELECT id, %s FROM %s WHERE id IN %s",
        SQL.identifier(field.name),
        SQL.identifier(records._table),
        tuple(records.ids),
    )
    stored = dict(records.env.execute_query(query))
    result = {}
    for res_id in records.ids:
        value = stored.get(res_id)
        # keys like "_fr_FR" are not languages
        result[res_id] = bool(value) and {
            lang: v for lang, v in value.items() if not lang.startswith("_")
        }
    return result


def _value(record, field):
    name = field.name
    if field.type == "many2one":
        return record[name].id
    if field.type == "many2many":
        return sorted(record[name].ids)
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

    def __init__(self, env, model_name):
        # values are read with it, so old and new ones are of one company and language
        self.env = env
        self.model_name = model_name
        self.old = defaultdict(dict)  # res_id -> {field: first old value}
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
            other_company = records.env.company != self.env.company
            if (
                not is_recordable_field(field, self.env.user)
                # its values would be read for the wrong company
                or (field.base_field.company_dependent and other_company)
            ):
                self.skipped.add(name)
            else:
                result.append(name)
        return result

    def read_old(self, records, vals):
        """Keep the values about to be overwritten. The first ones win."""
        # listed even without a tracked field: the record was written
        old = {res_id: self.old[res_id] for res_id in records.ids}
        for name in self.tracked_fields(records, vals):
            unread = records.with_env(self.env).browse(
                [i for i in old if name not in old[i]]
            )
            for res_id, value in snapshots(unread, name).items():
                old[res_id][name] = value

    def _read_new(self, records):
        """{id: {field: value}} of the written fields, as the call leaves them."""
        ids_by_field = defaultdict(list)
        for res_id in records.ids:
            for name in self.old[res_id]:
                ids_by_field[name].append(res_id)
        new = defaultdict(dict)
        for name, ids in ids_by_field.items():
            for res_id, value in snapshots(records.browse(ids), name).items():
                new[res_id][name] = value
        return new

    def save(self, kind, import_ref=False, file_name=False):
        """Create the change of this call, or add this batch to its import."""
        self.env.flush_all()  # pending computations may call write()
        change = self.env["rewindo.change"].sudo()
        if import_ref:
            change = self._find_change(import_ref)
        to_create, updated = self._merge_updated(change)
        records = self.env[self.model_name].browse(sorted(self.created)).exists()
        to_create += self._created_line_vals(records)
        if not change:
            if not to_create and not self.side_effects:
                return
            change = self._create_change(kind, import_ref, file_name)
        self._add_totals(change, updated, len(records))
        self.env["rewindo.change.line"].sudo().create(
            [dict(vals, change_id=change.id) for vals in to_create]
        )

    def _find_change(self, import_ref):
        """The change made by an earlier batch of this import."""
        return (
            self.env["rewindo.change"]
            .sudo()
            .search(
                [
                    ("import_ref", "=", import_ref),
                    ("user_id", "=", self.env.uid),
                    ("model_name", "=", self.model_name),
                    ("kind", "=", "import"),
                ],
                limit=1,
            )
        )

    def _merge_updated(self, change):
        """Update the existing lines of the records this call wrote.

        Return the values of the lines still to create and how much the number of
        updated records changes.
        """
        touched = [i for i in self.old if i not in self.created]
        # a record deleted during the call gets no line
        records = self.env[self.model_name].browse(touched).exists()
        new_values = self._read_new(records)
        lines = {}
        if change:
            domain = [("change_id", "=", change.id), ("res_id", "in", touched)]
            Line = self.env["rewindo.change.line"].sudo()
            lines = {line.res_id: line for line in Line.search(domain)}
        to_create = []
        updated = 0
        for record in records:
            res_id = record.id
            line = lines.get(res_id)
            if line and line.created:
                line.recorded_write_date = self._write_date(record)
                continue
            old, new = self.old[res_id], new_values[res_id]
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

    def _create_change(self, kind, import_ref, file_name):
        return (
            self.env["rewindo.change"]
            .sudo()
            .create(
                {
                    "user_id": self.env.uid,
                    "company_id": self.env.company.id,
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
