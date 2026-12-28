"""Read a bank message with a template. Pure Python, no ORM."""
import re
from decimal import Decimal

MAX_LENGTH = 1000
# One bounded class per placeholder. ASCII digits only.
PATTERNS = {
    'amount': r'(?P<amount>[0-9]{1,3}(?:,[0-9]{3}){1,2}(?:\.[0-9]{1,2})?'
              r'|[0-9]{1,9}(?:\.[0-9]{1,2})?)(?![0-9]|[.,][0-9])',
    'account': r'[*xX]{0,30}(?P<account>[0-9]{1,30})(?![0-9])',
    'sender': r'(?P<sender>.{1,80}?)',
    'reference': r'(?P<reference>[A-Za-z0-9]{1,40})(?![A-Za-z0-9])',
    'when': r'(?P<when>.{1,40}?)',
}
# Bidi and zero-width marks, vowel marks and tatweel are dropped.
TRANSLATION = dict.fromkeys([
    *range(0x200B, 0x2010), 0x061C, *range(0x202A, 0x202F),
    *range(0x2066, 0x206A), 0xFEFF, *range(0x064B, 0x0653), 0x0670, 0x0640,
])
for zero in (0x0660, 0x06F0):  # Arabic-Indic and Persian digits
    TRANSLATION.update({zero + digit: str(digit) for digit in range(10)})
TRANSLATION.update(str.maketrans('\u066b\u066cأإآ', '.,ااا'))


def normalize(text):
    return ' '.join(text.translate(TRANSLATION).split())


def _split(template):
    """Return the parts of the template: literals, with names at odd indexes."""
    if len(template) > MAX_LENGTH:
        raise ValueError("Template too long")
    parts = re.split(r'\{([^{}]*)\}', normalize(template))
    literals, names = parts[::2], parts[1::2]
    if any('{' in literal or '}' in literal for literal in literals):
        raise ValueError("Stray brace")
    if not all(literals[1:-1]):
        raise ValueError("Placeholders with nothing between them")
    if (set(names) - PATTERNS.keys() or len(names) != len(set(names))
            or not {'amount', 'account'} <= set(names)):
        raise ValueError("Missing, repeated or unknown placeholder")
    return parts


def check_template(template):
    """Raise ValueError if the template cannot be used."""
    _split(template)


def parse(template, text):
    """Return the values of the whole message, or None if it does not match."""
    parts = _split(template)
    if len(text) > MAX_LENGTH:
        return None
    text = normalize(text)
    lazy = ''.join(
        PATTERNS[part] if index % 2 else re.escape(part)
        for index, part in enumerate(parts))
    match = re.fullmatch(lazy, text)
    if not match:
        return None
    # The payer picks the sender name, which could fake a value: refuse two readings.
    # No length limit here, or a true name over it would leave only the fake one.
    greedy = re.sub(r'\.\{1,[0-9]+\}\?', '.+', lazy)
    if re.fullmatch(greedy, text).groupdict() != match.groupdict():
        return None
    values = dict.fromkeys(PATTERNS)
    values.update(match.groupdict())
    values['amount'] = Decimal(values['amount'].replace(',', ''))
    return values if values['amount'] else None
