from odoo import models

from .recorder import ATTR, Recorder
from .rules import is_excluded_model


class BaseImportImport(models.TransientModel):
    _inherit = "base_import.import"

    def execute_import(self, fields, columns, options, dryrun=False):
        cr = self.env.cr
        if dryrun or hasattr(cr, ATTR) or is_excluded_model(self.env[self.res_model]):
            return super().execute_import(fields, columns, options, dryrun=dryrun)
        rec = Recorder(self.env.user, self.res_model)
        setattr(cr, ATTR, rec)
        try:
            result = super().execute_import(fields, columns, options, dryrun=dryrun)
            # load() rolls everything back and returns no ids on error
            if result.get("ids"):
                rec.save(self.env, self)
            return result
        finally:
            delattr(cr, ATTR)
