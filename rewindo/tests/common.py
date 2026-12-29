import csv
import io

# PORT: 18.0 and 19.0 take raw bytes in base_import.import.file, without BinaryBytes
from odoo.tools.binary import BinaryBytes

PARTNER_MANAGER_GROUPS = "base.group_user,base.group_partner_manager"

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
            "file": BinaryBytes(out.getvalue().encode()),
            "file_type": "text/csv",
            "file_name": "test.csv",
        }
    )


def do_import(env, model, columns, rows, dryrun=False):
    wizard = make_import(env, model, columns, rows)
    return wizard.execute_import(columns, columns, dict(OPTIONS), dryrun=dryrun)


def search_changes(env):
    return env["rewindo.change"].search([])
