from odoo import api, models

from .recorder import current_recorder, snapshot


class Base(models.AbstractModel):
    _inherit = "base"

    def write(self, vals):
        rec = current_recorder(self.env.cr)
        if rec is None:
            return super().write(vals)
        if self._name != rec.model_name:
            rec.count(self, "write")
            return super().write(vals)
        records = self.browse([i for i in self.ids if i not in rec.created])
        names = rec.tracked_fields(records, vals) if records else []
        for record in records:
            old = rec.old[record.id]
            for name in names:
                if name not in old:
                    old[name] = snapshot(record, name)
        result = super().write(vals)
        for record in records:
            for name in names:
                rec.new[record.id][name] = snapshot(record, name)
        return result

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        rec = current_recorder(self.env.cr)
        if rec is None:
            return records
        if self._name == rec.model_name:
            rec.created.update(records.ids)
        else:
            rec.count(records, "create")
        return records
