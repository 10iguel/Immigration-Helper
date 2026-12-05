"""Saving a user's details and using them to fill in blank official forms."""
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from immigration_helper.accounts import User
from immigration_helper.models import FormId
from immigration_helper.profiles.form_layouts import LAYOUTS, FormLayout
from immigration_helper.profiles.models import Profile
from immigration_helper.review import OfficialForm, fill_form, read_official_form


class ProfileNotFoundError(Exception):
    """The user hasn't saved any details yet."""


class FormNotFillableError(Exception):
    """ClearPath can't fill in this form with saved details."""


class ProfileStore(Protocol):
    def load(self, user_id: int) -> Profile | None: ...

    def save(self, user_id: int, profile: Profile) -> None:
        """Replaces the user's saved details."""

    def delete(self, user_id: int) -> bool:
        """True if the user had saved details."""


@dataclass(frozen=True)
class _BlankForm:
    layout: FormLayout
    pdf: bytes
    copies: dict[str, str]  # read-only copy -> the field it copies, e.g. the A-Number at the top of each page

    @classmethod
    def of(cls, layout: FormLayout, pdf: bytes, official: OfficialForm) -> "_BlankForm":
        missing = layout.field_names - official.field_names
        if missing:  # fails at startup, not when a user asks for the form
            raise ValueError(f"The blank Form {layout.form} has no fields named {', '.join(sorted(missing))}.")
        # Adobe fills the copies with the form's own scripts, which other PDF readers don't run, so fill them here.
        originals = {form_field.short_name: form_field.name for form_field in official.fields
                     if form_field.name in layout.field_names and not form_field.is_copy}
        copies = {form_field.name: originals[form_field.short_name] for form_field in official.fields
                  if form_field.is_copy and form_field.short_name in originals}
        return cls(layout, pdf, copies)

    def filled(self, profile: Profile) -> bytes:
        values = self.layout.values(profile)
        values.text.update({copy: values.text[original] for copy, original in self.copies.items()
                            if original in values.text})
        return fill_form(self.pdf, values.text, values.checked)


class ProfileService:
    def __init__(self, store: ProfileStore, blank_forms: Iterable[bytes], layouts: Iterable[FormLayout] = LAYOUTS):
        """``blank_forms`` are the PDFs downloaded from uscis.gov (data/forms); each layout needs its form's PDF."""
        blanks: dict[FormId, tuple[bytes, OfficialForm]] = {}
        for pdf in blank_forms:
            official = read_official_form(pdf)
            blanks[official.form] = (pdf, official)
        self._store = store
        self._forms: dict[FormId, _BlankForm] = {}
        for layout in layouts:
            if layout.form not in blanks:
                raise ValueError(f"No blank Form {layout.form} was given, so it can't be filled in.")
            self._forms[layout.form] = _BlankForm.of(layout, *blanks[layout.form])

    def fillable_forms(self) -> list[FormLayout]:
        """The forms that can be filled in with saved details, and which details each one uses."""
        return [blank.layout for blank in self._forms.values()]

    def profile(self, user: User) -> Profile:
        """The saved details, or an empty profile when there are none."""
        return self._store.load(user.user_id) or Profile()

    def save(self, user: User, profile: Profile) -> None:
        """Saving an empty profile deletes the saved details."""
        if profile.is_empty():
            self._store.delete(user.user_id)
        else:
            self._store.save(user.user_id, profile)

    def delete(self, user: User) -> None:
        if not self._store.delete(user.user_id):
            raise ProfileNotFoundError()

    def filled_form(self, user: User, form: FormId) -> bytes:
        """The blank form with the user's details filled in, built in memory and never stored."""
        blank = self._forms.get(form)
        if blank is None:
            raise FormNotFillableError()
        profile = self._store.load(user.user_id)
        if profile is None:
            raise ProfileNotFoundError()
        return blank.filled(profile)
