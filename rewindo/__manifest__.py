{
    "name": "Rewindo",
    "summary": "Record imports and bulk edits so that big mistakes can be undone",
    "version": "18.0.0.1.0",
    "license": "LGPL-3",
    "author": "Samy Mostafa Shaawat",
    "website": "https://github.com/SamyShaawat/rewindo",
    "category": "Extra Tools",
    "depends": ["base_import", "web"],
    # PORT: 20.0 uses ir.access.csv instead of ir.model.access.csv and ir.rule
    "data": ["security/ir.model.access.csv", "security/rewindo_security.xml"],
    "assets": {"web.assets_tests": ["rewindo/static/tests/tours/**/*"]},
    "installable": True,
    "application": False,
}
