"""Runs a form's checks and attaches the instruction passage behind each one."""
from collections.abc import Callable
from datetime import date

from immigration_helper.answering import Citation
from immigration_helper.models import Chunk, FormId
from immigration_helper.review.filled_form import FilledForm, Issue, Rule, Severity
from immigration_helper.review.format_rules import format_rules
from immigration_helper.review.i765_rules import i765_rules
from immigration_helper.review.locations import FieldLocator
from immigration_helper.review.official_forms import OfficialForms

I765 = FormId("I-765")


class FormReviewer:
    """Deterministic checks (no AI): the same form always gets the same result. Form I-765 gets every item checked,
    each citing its instruction passage; the other official forms get the format checks that work on any form."""

    def __init__(self, chunks: list[Chunk], official: OfficialForms, today: Callable[[], date] = date.today):
        self._official = official
        for form in official:  # the rules and citations assume the form and its instructions are the same edition
            editions = {chunk.edition for chunk in chunks if chunk.form == form.form}
            if editions and editions != {form.edition}:
                raise ValueError(f"Form {form.form} is the {form.edition} edition, but its instructions aren't")
        self._rules: dict[FormId, list[Rule]] = {form.form: format_rules(form, today) for form in official}
        self._rules[I765] = i765_rules(today)
        instructions = [chunk for chunk in chunks if chunk.form == I765]
        # Resolved once at startup, so a phrase that no longer matches the instructions fails loudly, not silently.
        self._labels = {rule.instruction_phrase: _citation_for(rule.instruction_phrase, instructions)
                        for rule in self._rules[I765] if rule.instruction_phrase}
        self._locators = {form.form: FieldLocator(form) for form in official}
        for rule in self._rules[I765]:  # every issue can point at its place in the PDF
            if I765 in self._locators and not self._locators[I765].fields_at(rule.location):
                raise ValueError(f"No field of Form I-765 is at {rule.location!r}")

    def checks_every_item(self, form: FormId) -> bool:
        """True for forms with a rule for every item; the others get format checks only."""
        return form == I765

    def fields_at(self, form: FormId, location: str) -> tuple[str, ...]:
        """The names of the form's fields at an issue's location, e.g. ("Page2[0].Line7_AlienNumber[0]",)."""
        locator = self._locators.get(form)
        return locator.fields_at(location) if locator else ()

    def review(self, form: FilledForm) -> list[Issue]:
        """Raises UnreadableFormError, with a message for the user, if the upload isn't an official USCIS form."""
        self._official.verify(form)
        issues = [Issue(severity, rule.location, message, self._labels.get(rule.instruction_phrase))
                  for rule in self._rules[form.form] for severity, message in rule.check(form)]
        return sorted(issues, key=lambda issue: issue.severity is not Severity.ERROR)  # errors first, stable order


def _citation_for(phrase: str, instructions: list[Chunk]) -> str:
    for chunk in instructions:
        if chunk.contains(phrase):
            return Citation.of(chunk).label
    raise ValueError(f"No instruction passage contains the review phrase {phrase!r}")


__all__ = ["FormReviewer", "I765", "Rule"]
