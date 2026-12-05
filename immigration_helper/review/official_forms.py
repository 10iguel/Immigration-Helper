"""The blank forms downloaded from uscis.gov, used to accept only real USCIS forms."""
from collections.abc import Iterable, Iterator
from pathlib import Path

from immigration_helper.models import FormId
from immigration_helper.review.filled_form import FilledForm, OfficialForm
from immigration_helper.review.pdf_form import UnreadableFormError, read_official_form


class OfficialForms:
    """An upload is checked only if it has exactly the fillable fields of one of these forms, in the same edition.
    So any other PDF is rejected, whatever it's named or whatever its text says. Everything ClearPath knows about a
    field (what it's for, where it is) comes from these official copies, never from the upload."""

    def __init__(self, forms: Iterable[OfficialForm]):
        self._forms = {official.form: official for official in forms}
        if not self._forms:
            raise ValueError("No official forms are loaded, so uploads can't be checked")

    @classmethod
    def load(cls, forms_dir: Path) -> "OfficialForms":
        return cls(read_official_form(path.read_bytes()) for path in blank_form_paths(forms_dir))

    def __iter__(self) -> Iterator[OfficialForm]:
        return iter(self._forms.values())

    def verify(self, upload: FilledForm) -> OfficialForm:
        """The official form the upload is a filled-in copy of. Raises UnreadableFormError, with a message for the
        user, if it isn't one."""
        official = self._forms.get(upload.form)
        if official is None:
            supported = ", ".join(str(form) for form in self._forms)
            raise UnreadableFormError(f"ClearPath can check Forms {supported}, not Form {upload.form}.")
        if upload.edition != official.edition:
            raise UnreadableFormError(
                f"This is the {upload.edition:%m/%d/%y} edition of Form {upload.form}, but ClearPath checks the "
                f"{official.edition:%m/%d/%y} edition. Download the current form from {_page(upload.form)}, fill it "
                "in, and upload it again.")
        if set(upload.values) != official.field_names:
            raise UnreadableFormError(
                f"This PDF says it's Form {upload.form}, but its fillable fields don't match the official form. "
                f"Fill in the form downloaded from {_page(upload.form)} and upload that file.")
        return official


def blank_form_paths(forms_dir: Path) -> list[Path]:
    """Every blank form in the folder (i-765.pdf, ...); the instruction PDFs (i-765instr.pdf) are left out."""
    return [path for path in sorted(forms_dir.glob("i-*.pdf")) if not path.stem.endswith("instr")]


def _page(form: FormId) -> str:
    return f"uscis.gov/{str(form).lower()}"
