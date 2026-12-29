from odoo import models

from .recorder import current_recorder, recording
from .rules import is_excluded_model


class BaseImportImport(models.TransientModel):
    _inherit = "base_import.import"

    def execute_import(self, fields, columns, options, dryrun=False):
        if (
            dryrun
            or current_recorder(self.env.cr)
            or is_excluded_model(self.env[self.res_model])
        ):
            return super().execute_import(fields, columns, options, dryrun=dryrun)
        with recording(self.env, self.res_model) as rec:
            result = super().execute_import(fields, columns, options, dryrun=dryrun)
            # load() rolls everything back and returns no ids on error
            if result.get("ids"):
                rec.save(
                    self.env, "import", import_ref=self.id, file_name=self.file_name
                )
            return result
