"""Format checks that work on any official USCIS form: dates, A-Numbers, Social Security numbers, ZIP codes, email
addresses and signature boxes.

They're built from the official PDF's own fields (data/forms), never from the upload: which fields hold a date or an
A-Number comes from the field names USCIS gave them, and the location from the description each field has for screen
readers ("Part 2. ... 8. Enter Alien Registration Number"). Empty fields aren't judged, because which items are
required differs per form and per person; Form I-765 has its own, complete rules (i765_rules.py).
"""
import re
from collections.abc import Callable
from datetime import date
from enum import Enum

from immigration_helper.review.filled_form import (
    Finding,
    FilledForm,
    FormField,
    OfficialForm,
    Rule,
    Severity,
    parse_form_date,
)
from immigration_helper.review.locations import field_location
from immigration_helper.review.values import has_digits, is_email, is_not_applicable


class FieldKind(Enum):
    DATE_OF_BIRTH = "date of birth"
    DATE = "date"
    A_NUMBER = "A-Number"
    SSN = "Social Security number"
    ZIP_CODE = "ZIP code"
    EMAIL = "email address"
    SIGNATURE = "signature"


# Matched against the short field name, e.g. "Pt2Line8_DateofBirth". The first match wins. Case
# matters, so "BusinessName" isn't taken for an SSN.
_NAME_PATTERNS = [
    (FieldKind.DATE_OF_BIRTH, re.compile(r"DOB|Dateof[Bb]irth|DateOfBirth")),
    (FieldKind.DATE, re.compile(r"Date")),
    (FieldKind.A_NUMBER, re.compile(r"AlienNumber|ANumber")),
    (FieldKind.SSN, re.compile(r"SSN|SocialSecurity")),
    (FieldKind.ZIP_CODE, re.compile(r"Zip|ZIP")),
    (FieldKind.EMAIL, re.compile(r"Email|EMail")),
]
_SIGNATURE_LABEL = re.compile(r"can ?not be type ?written", re.IGNORECASE)  # the applicant's own signature boxes
_ALLOWED_IN_DATES = ("PRESENT",)  # e.g. an address history's "Date To", which the form fills in with PRESENT

_MESSAGES = {
    FieldKind.A_NUMBER: 'The A-Number should be 9 digits, or "N/A" if you don\'t have one.',
    FieldKind.SSN: "The Social Security number should be 9 digits.",
    FieldKind.ZIP_CODE: "The ZIP code should be 5 digits (or ZIP+4, like 12345-6789).",
    FieldKind.EMAIL: "The email address doesn't look like an email address.",
    FieldKind.SIGNATURE: "Something is typed in a signature box. Print the form and sign it by hand; a typed name "
                         "isn't accepted.",
}


def format_rules(official: OfficialForm, today: Callable[[], date] = date.today) -> list[Rule]:
    """One check for every field of the form that holds a date, number, email address or signature."""
    rules = []
    for form_field in official.fields:
        kind = _kind(form_field)
        if kind is not None:
            rules.append(Rule(field_location(form_field), None, _check(form_field.name, kind, today)))
    return rules


def _kind(form_field: FormField) -> FieldKind | None:
    if not form_field.is_text or form_field.is_copy:
        return None
    if _SIGNATURE_LABEL.search(form_field.label):
        return FieldKind.SIGNATURE
    return next((kind for kind, pattern in _NAME_PATTERNS if pattern.search(form_field.short_name)), None)


def _check(name: str, kind: FieldKind, today: Callable[[], date]) -> Callable[[FilledForm], list[Finding]]:
    def check(form: FilledForm) -> list[Finding]:
        value = form.text(name)
        if not value:
            return []
        problem = _problem(value, kind, today())
        return [(Severity.ERROR, problem)] if problem else []
    return check


def _problem(value: str, kind: FieldKind, today: date) -> str | None:
    if kind is FieldKind.SIGNATURE:
        return _MESSAGES[kind]
    if is_not_applicable(value):
        return None
    if kind in (FieldKind.DATE, FieldKind.DATE_OF_BIRTH):
        if value.upper() in _ALLOWED_IN_DATES:
            return None
        when = parse_form_date(value)
        if when is None:
            return f"This {kind.value} isn't a real date in mm/dd/yyyy format (for example 10/05/1967)."
        if kind is FieldKind.DATE_OF_BIRTH and not date(1900, 1, 1) <= when < today:
            return "This date of birth is in the future or too far in the past. Check the year."
        return None
    valid = {
        FieldKind.A_NUMBER: lambda: has_digits(value.upper().removeprefix("A"), 9),
        FieldKind.SSN: lambda: has_digits(value, 9),
        FieldKind.ZIP_CODE: lambda: re.fullmatch(r"\d{5}(-\d{4})?", value) is not None,
        FieldKind.EMAIL: lambda: is_email(value),
    }[kind]
    return None if valid() else _MESSAGES[kind]
