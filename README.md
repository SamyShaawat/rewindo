# Rewindo

[![ci](https://github.com/SamyShaawat/rewindo/actions/workflows/ci.yml/badge.svg?branch=19.0)](https://github.com/SamyShaawat/rewindo/actions/workflows/ci.yml)
![License: LGPL-3](https://img.shields.io/badge/license-LGPL--3-blue.svg) ![Odoo 19.0](https://img.shields.io/badge/odoo-19.0-875a7b.svg) [![Support](https://img.shields.io/badge/support-issues-blue.svg)](SUPPORT.md) [![Security](https://img.shields.io/badge/security-policy-green.svg)](SECURITY.md) [![Contributing](https://img.shields.io/badge/contributing-guide-lightgrey.svg)](CONTRIBUTING.md)

Rewindo is an undo button for big mistakes in Odoo. Import the wrong file or change hundreds of records at once, then put the old values back.

**In development, not usable yet.**

Work happens on the `20.0` branch first; each change is then ported to this branch.

## How it will work

1. Rewindo records imports and bulk edits, including bulk archive and unarchive, as they happen.
2. Before undoing, you see a preview of what will change.
3. Values that were changed again later are kept, unless you choose otherwise.
4. It works with your normal Odoo permissions.

Also planned for the first version:

- See changes before importing: how many records will be created and updated, with old and new values. Nothing is saved.
- Choose what to undo: the whole change, some records or some fields.
- Import history: file name, who, when and how many records.
- Download an Excel report of a change.
- A documented way for other modules to make their own changes undoable.

## What it does not do

- It cannot undo sent emails, confirmed invoices, stock moves or automatic actions that already ran.
- It only covers changes made after it is installed.
- It does not restore deleted records. That is planned for a later version.
- It does not add new file types to Odoo's import. You keep using Odoo's own CSV and Excel import.

## Versions

| Odoo | Branch | Status |
|---|---|---|
| 20.0 | `20.0` (reference) | Planned |
| 19.0 | `19.0` (this branch) | Planned |
| 18.0 | `18.0` | Planned |

## Install

These steps are valid after the first release; the module is still in development.

The repository will hold one module, the folder `rewindo/`. Clone the branch for your Odoo version, add the clone (the repository root, not the module folder) to `addons_path`, update the apps list and install the module.

```bash
git clone --branch <version> https://github.com/SamyShaawat/rewindo.git /path/to/extra-addons/rewindo
# odoo.conf: addons_path = ...,/path/to/extra-addons/rewindo
```

## Documentation

- [Developer guide](docs/developer-guide.md)
- [Changelog](CHANGELOG.md)

## Contributing

Every change is a pull request against the version branch. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Questions and bugs: [SUPPORT.md](SUPPORT.md). Vulnerabilities: [SECURITY.md](SECURITY.md).

Earlier bank transfer code is on the `archive/instapay-*` branches and is not maintained.

## License

LGPL-3, see [LICENSE](LICENSE). Author: Samy Mostafa Shaawat.

## Independence

Rewindo is an independent project. It is not affiliated with or endorsed by Odoo S.A. All trademarks belong to their owners.
