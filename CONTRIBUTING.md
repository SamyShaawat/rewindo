# Contributing to Weslet

Be kind: see the [Code of Conduct](CODE_OF_CONDUCT.md). Setup is in the [developer guide](docs/developer-guide.md). Bugs and ideas go to [Issues](https://github.com/SamyShaawat/weslet/issues), security reports to [SECURITY.md](SECURITY.md).

**Never post real bank messages, names, account numbers, references or balances** in issues, pull requests, code or tests. Use made-up values.

## Branches and pull requests

- One branch per Odoo version: `20.0` (reference), `19.0`, `18.0`. Changes reach them only through pull requests.
- Branch from the version you are changing and name it `<type>/<series>-<topic>`, for example `fix/20.0-matching`.
- Fill in the pull request template. CI must pass before merge.
- Changes are made on `20.0` first, then ported with one pull request per version. Mark version differences with a `# PORT:` comment.
- Outside contributors sign off each commit (`git commit -s`, [Developer Certificate of Origin](https://developercertificate.org/)).

## Before opening the pull request

```bash
pre-commit run --all-files
python3 scripts/check_public_safe.py --self-test
python3 scripts/check_public_safe.py
```

A made-up reference of 9 or more digits used in a test must be added to the allowlist in `scripts/check_public_safe.py`.
