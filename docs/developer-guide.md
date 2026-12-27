# Weslet: developer guide

The module is in development, not usable yet. This guide covers how to work on the repository.

## Branches

| Branch | Odoo |
|---|---|
| `20.0` | 20.0, default and reference |
| `19.0` | 19.0 |
| `18.0` | 18.0 |

Changes are made on `20.0` first and ported with one pull request per version. See [CONTRIBUTING.md](../CONTRIBUTING.md).

## Local clone per Odoo version

Keep one clone inside each Odoo source checkout, on the branch of the same version:

```bash
git clone --branch <version> https://github.com/SamyShaawat/weslet.git odoo-<version>/addons/weslet
```

The module is the folder `pos_transfer_verification/` inside the clone, so add the clone itself (not the module folder) to `addons_path`.

## Running the tests

From the Odoo checkout, with a throwaway database and a free port:

```bash
./odoo-bin -c odoo.conf --addons-path=addons/weslet,addons,odoo/addons -d <db> \
  -i pos_transfer_verification --test-tags /pos_transfer_verification \
  --http-port=<port> --stop-after-init
```

On 20.0 install `pos_transfer_verification,pos_stock`. Success is `0 failed, 0 error(s)`; Odoo exits 0 even when tests fail, so read that line.

## Version differences

The code is the same on every version where possible. A difference lives in one small place marked with a `# PORT:` comment that says what differs. Do not scatter version checks.
