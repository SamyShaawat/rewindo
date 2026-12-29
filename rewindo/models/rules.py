"""What Rewindo never records: secret or unwritable fields, technical models."""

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

SKIP_TYPES = ("binary", "one2many", "properties", "properties_definition")


def is_secret_field(name):
    return bool(SECRET.search(name))


def is_recordable_field(field, user):
    return not (
        field.type in SKIP_TYPES
        or callable(field.translate)
        or is_secret_field(field.name)
        or (
            field.compute
            and not field.store
            and not field.inherited
            and (field.related or not field.inverse)
        )
        # the importing user's groups, even when the write is done in sudo
        or (field.groups and not user.has_groups(field.groups))
    )


def is_excluded_model(model):
    return (
        model._abstract or model._transient or model._name.startswith(EXCLUDED_PREFIXES)
    )
