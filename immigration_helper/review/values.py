"""Checks of single values typed into a form, shared by every form's rules."""
import re

_SEPARATORS = re.compile(r"[\s()\-.]")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def is_not_applicable(text: str) -> bool:
    """ "N/A" or "None", which the instructions ask for when a question doesn't apply."""
    return text.upper() in ("N/A", "NA", "NONE")


def has_digits(text: str, count: int) -> bool:
    """Whether ``text`` is exactly ``count`` digits, ignoring the spaces, dashes, dots and brackets people type."""
    return re.fullmatch(rf"\d{{{count}}}", _SEPARATORS.sub("", text)) is not None


def is_email(text: str) -> bool:
    return _EMAIL.fullmatch(text) is not None
