{
    "name": "Rewindo",
    "summary": "Record imports and bulk edits so that big mistakes can be undone",
    "version": "20.0.0.1.0",
    "license": "LGPL-3",
    "author": "Samy Mostafa Shaawat",
    "website": "https://github.com/SamyShaawat/rewindo",
    "category": "Extra Tools",
    "depends": ["base_import", "web"],
    # PORT: 18.0 and 19.0 use ir.model.access.csv and ir.rule instead of ir.access.csv
    "data": ["security/ir.access.csv"],
    "assets": {"web.assets_tests": ["rewindo/static/tests/tours/**/*"]},
    "installable": True,
    "application": False,
}
