"""What Rewindo never records: secret fields and technical models."""

import re

SECRET = re.compile(
    r"passw|passphrase|secret|token|credential|api_?key|private_?key"
    r"|(?<![a-z0-9])(key|pin|cvc|cvv)(?![a-z0-9])",
    re.IGNORECASE,
)

EXCLUDED_PREFIXES = (
    "ir.",
    "res.users",
    "res.groups",
    "res.config",
    "base.",
    "base_import.",
    "bus.",
    "rewindo.",
)


def is_secret_field(name):
    return bool(SECRET.search(name))


def is_excluded_model(model):
    return (
        model._abstract or model._transient or model._name.startswith(EXCLUDED_PREFIXES)
    )
