from odoo import api, models

from .recorder import current_recorder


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
        if records:
            rec.read_old(records, vals)
        return super().write(vals)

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
