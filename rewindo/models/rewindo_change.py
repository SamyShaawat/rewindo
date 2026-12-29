from odoo import fields, models


class RewindoChange(models.Model):
    _name = "rewindo.change"
    _description = "Recorded Change"
    _order = "id desc"

    user_id = fields.Many2one("res.users", string="User", required=True, index=True)
    company_id = fields.Many2one("res.company", string="Company", required=True)
    kind = fields.Selection(
        [
            ("import", "Import"),
            ("edit", "Bulk edit"),
            ("archive", "Bulk archive"),
            ("unarchive", "Bulk unarchive"),
        ],
        required=True,
    )
    model_name = fields.Char(string="Model", required=True)
    import_ref = fields.Integer(string="Import Reference", index=True)
    file_name = fields.Char()
    updated_count = fields.Integer(string="Updated Records")
    created_count = fields.Integer(string="Created Records")
    side_effects = fields.Json(string="Changes on Other Models")
    skipped_fields = fields.Json()
    line_ids = fields.One2many("rewindo.change.line", "change_id", string="Lines")


class RewindoChangeLine(models.Model):
    _name = "rewindo.change.line"
    _description = "Recorded Change Line"

    change_id = fields.Many2one(
        "rewindo.change",
        string="Change",
        required=True,
        ondelete="cascade",
        index=True,
    )
    res_id = fields.Integer(string="Record ID", required=True)
    created = fields.Boolean()
    old = fields.Json(string="Old Values")
    new = fields.Json(string="New Values")
    recorded_write_date = fields.Datetime()
