"""Reads the values someone typed into a fillable USCIS PDF form, and fills one in."""
import re
from collections.abc import Collection, Iterator, Mapping
from contextlib import contextmanager
from datetime import date, datetime

import pymupdf

from immigration_helper.models import FormId
from immigration_helper.review.filled_form import FilledForm, FormField, OfficialForm

# The footer of every page, e.g. "Form I-765   Edition   08/21/25".
_FOOTER = re.compile(r"Form\s+(I-\d{3}[A-Z]?)\s+Edition\s+(\d{2}/\d{2}/\d{2})")
_FIELD_PREFIX = "form1[0]."


class UnreadableFormError(ValueError):
    """The upload isn't a fillable USCIS form we can read. The message is safe to show the user."""


def read_filled_form(data: bytes) -> FilledForm:
    """The values typed into an uploaded form. Only the form fields and the first page's footer are read: other text
    in the PDF is never read, so nothing written in it can act as instructions."""
    with _open_form(data) as (document, form, edition):
        values = {
            widget.field_name.removeprefix(_FIELD_PREFIX): str(widget.field_value or "")
            for page in document
            for widget in page.widgets()
        }
    if not values:
        raise UnreadableFormError("This PDF has no fillable fields. Fill in the official form from uscis.gov "
                                  "on a computer, save it, and upload that file.")
    return FilledForm(form, edition, values)


def read_official_form(data: bytes) -> OfficialForm:
    """The fields of a blank form downloaded from uscis.gov, with the description USCIS gives each one."""
    with _open_form(data) as (document, form, edition):
        fields = tuple(
            FormField(widget.field_name.removeprefix(_FIELD_PREFIX), " ".join((widget.field_label or "").split()),
                      page.number + 1, widget.field_type_string == "Text")
            for page in document
            for widget in page.widgets()
        )
    return OfficialForm(form, edition, fields)


@contextmanager
def _open_form(data: bytes) -> Iterator[tuple[pymupdf.Document, FormId, date]]:
    if not data.startswith(b"%PDF"):
        raise UnreadableFormError("This file isn't a PDF. Upload the filled-in form as a PDF.")
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except (RuntimeError, ValueError) as error:  # pymupdf's errors for damaged files
        raise UnreadableFormError("This PDF couldn't be opened. It may be damaged.") from error
    with document:
        footer = _FOOTER.search(document[0].get_text()) if document.page_count else None
        if footer is None:
            raise UnreadableFormError("This doesn't look like a USCIS form: its footer has no form number.")
        yield document, FormId(footer.group(1)), datetime.strptime(footer.group(2), "%m/%d/%y").date()


def fill_form(blank: bytes, text: Mapping[str, str], checked: Collection[str] = ()) -> bytes:
    """A copy of a fillable form with these text values and checked boxes. Field names are as in FilledForm,
    e.g. "Page2[0].Line7_AlienNumber[0]". The copy is built in memory and nothing is written to disk."""
    with pymupdf.open(stream=blank, filetype="pdf") as document:
        for page in document:
            for widget in page.widgets():
                name = widget.field_name.removeprefix(_FIELD_PREFIX)
                if name in text:
                    widget.field_value = text[name]
                    widget.update()
                elif name in checked:
                    widget.field_value = widget.on_state()
                    widget.update()
        return document.tobytes()
