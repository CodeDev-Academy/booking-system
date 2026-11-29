"""Strict type coercion helpers for request payloads.

Audit F9 (2026-11-26): the admin staff/doctor endpoints used `bool(value)`,
which turns the *string* "false" into `True`. An admin (or any script) that
sent `{"is_active": "false"}` therefore REACTIVATED a suspended account. These
helpers refuse to guess: anything that is not a recognisable boolean raises a
DRF ValidationError instead of silently flipping the value.
"""

from rest_framework.exceptions import ValidationError

_TRUE = {'true', '1', 'yes', 'on'}
_FALSE = {'false', '0', 'no', 'off'}


def parse_bool(value, field='value'):
    """Return a real bool, or raise ValidationError for anything ambiguous.

    Accepts real booleans, 0/1 integers, and the usual boolean strings.
    Rejects everything else (including "", None, 2, "maybe") so a typo can
    never change a security-relevant flag by accident.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalised = value.strip().lower()
        if normalised in _TRUE:
            return True
        if normalised in _FALSE:
            return False
    raise ValidationError({field: 'Must be a boolean (true/false).'})
