# Weslet (وصلت, "it arrived")

[![ci](https://github.com/SamyShaawat/weslet/actions/workflows/ci.yml/badge.svg?branch=19.0)](https://github.com/SamyShaawat/weslet/actions/workflows/ci.yml)
![License: LGPL-3](https://img.shields.io/badge/license-LGPL--3-blue.svg) ![Odoo 19.0](https://img.shields.io/badge/odoo-19.0-875a7b.svg) [![Support](https://img.shields.io/badge/support-issues-blue.svg)](SUPPORT.md) [![Security](https://img.shields.io/badge/security-policy-green.svg)](SECURITY.md) [![Contributing](https://img.shields.io/badge/contributing-guide-lightgrey.svg)](CONTRIBUTING.md)

An Odoo Point of Sale add-on that lets the cashier match a sale to an instant bank transfer (such as InstaPay) that the shop's bank reported.

**In development, not usable yet.**

Work happens on the `20.0` branch first; this branch follows when the module is ported.

## How it will work

1. The customer pays the shop by instant bank transfer.
2. The bank sends a "money received" SMS to the shop's Android phone, which forwards it to Odoo.
3. At the till, the cashier picks the matching transfer for the sale.
4. The server lets each transfer pay only one order. The owner handles exceptions.
5. Later, the bank statement confirms that the money arrived.

## What it does not do

- An SMS alert is a signal that money arrived, not proof. The bank statement is the confirmation.
- It does not move money, take payments or connect to your bank account.
- It does not connect to InstaPay. It reads the SMS alerts your bank already sends.
- It does not rely on a receipt or screenshot shown by the customer.

## Versions

| Odoo | Branch | Status |
|---|---|---|
| 20.0 | `20.0` (reference) | In development |
| 19.0 | `19.0` (this branch) | Planned |
| 18.0 | `18.0` | Planned |

## Install

These steps are valid after the first release; there is no module to install yet.

The repository will hold one module, the folder `pos_transfer_verification/`. It needs only Odoo's Point of Sale app. Clone the branch for your Odoo version, add the clone (the repository root, not the module folder) to `addons_path`, update the apps list and install the module.

```bash
git clone --branch <version> https://github.com/SamyShaawat/weslet.git /path/to/extra-addons/weslet
# odoo.conf: addons_path = ...,/path/to/extra-addons/weslet
```

## Documentation

- [Developer guide](docs/developer-guide.md)
- [Changelog](CHANGELOG.md)

## Contributing

Every change is a pull request against the version branch. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Questions and bugs: [SUPPORT.md](SUPPORT.md). Vulnerabilities: [SECURITY.md](SECURITY.md).

## License

LGPL-3, see [LICENSE](LICENSE). Author: Samy Mostafa Shaawat.

## Independence

Weslet is an independent project. It is not affiliated with or endorsed by InstaPay, any bank, or Odoo S.A. All trademarks belong to their owners.
