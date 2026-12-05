"""Fills the official fillable Form I-765 with FAKE data, so form review is tested on real PDFs without real people."""
import functools
from pathlib import Path

from immigration_helper.review import OfficialForms, blank_form_paths, fill_form
from immigration_helper.review import i765_rules as fields

FORMS_DIR = Path("data/forms")
I765_PDF = FORMS_DIR / "i-765.pdf"


@functools.cache
def official_forms() -> OfficialForms:
    """The blank official forms, read once for all tests."""
    return OfficialForms.load(FORMS_DIR)


@functools.cache
def blank_forms() -> tuple[bytes, ...]:
    """The blank official PDFs, as My details fills them in."""
    return tuple(path.read_bytes() for path in blank_form_paths(FORMS_DIR))


# A correctly filled form. Every value is made up.
CORRECT_TEXT = {
    fields.FAMILY_NAME: "Testperson",
    fields.GIVEN_NAME: "Alex",
    fields.MAILING_ADDRESS["street number and name (5.b)"]: "100 Example St",
    fields.MAILING_ADDRESS["city or town (5.d)"]: "Provo",
    fields.MAILING_ADDRESS["state (5.e)"]: "UT",
    fields.MAILING_ADDRESS["ZIP code (5.f)"]: "84601",
    fields.A_NUMBER: "N/A",
    fields.DATE_OF_BIRTH: "05/14/1990",
    fields.CATEGORY[0]: "c",
    fields.CATEGORY[1]: "9",
    fields.OTHER_NAMES[0]: "N/A",
    fields.CITIZENSHIP[0]: "Peru",
    fields.CITY_OF_BIRTH: "Lima",
    fields.STATE_OF_BIRTH: "Lima",
    fields.COUNTRY_OF_BIRTH: "Peru",
    fields.I94_NUMBER: "12345678901",
    fields.PASSPORT: "X0000000",
    fields.DOCUMENT_COUNTRY: "Peru",
    fields.DOCUMENT_EXPIRES: "01/31/2030",
    fields.LAST_ARRIVAL_DATE: "06/01/2024",
    fields.LAST_ARRIVAL_PLACE: "Miami, FL",
    fields.STATUS_AT_LAST_ARRIVAL: "B-2 visitor",
    fields.CURRENT_STATUS: "B-2 visitor",
    fields.DAYTIME_PHONE: "8015550100",
    fields.SIGNATURE_DATE: "11/01/2026",
}
CORRECT_CHECKED = {fields.REASON[0], fields.SEX[0], fields.MARITAL_STATUS[2], fields.SAME_ADDRESS_YES,
                   fields.PREVIOUS_I765[1], fields.READ_IT_MYSELF}


def fill_i765(text: dict[str, str] | None = None, checked: set[str] | None = None) -> bytes:
    """The I-765 PDF with these text values and checked boxes (defaults: the correct form)."""
    return fill_form(I765_PDF.read_bytes(), CORRECT_TEXT if text is None else text,
                     CORRECT_CHECKED if checked is None else checked)
