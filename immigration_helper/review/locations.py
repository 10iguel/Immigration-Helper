"""Places on a form, such as "Part 2, Item Number 8" or "Part 2, Item Numbers 5.a. - 5.f.", and the fields at them.

A field's place comes from the description the official PDF gives it for screen readers ("Part 2. ... 8. Enter
Alien Registration Number"), never from an upload.
"""
import re
from dataclasses import dataclass

from immigration_helper.review.filled_form import FormField, OfficialForm

_PART = re.compile(r"Part\s+(\d+)\.")
_ITEM = re.compile(r"(?<!\w)(\d{1,2})\.\s*(?:([A-Za-z])\.?\s+)?(?=[A-Z(])")
_LOCATION = re.compile(r"Part (\d+)(?:, Item Numbers? (.+))?")
_ITEM_IN_LOCATION = re.compile(r"(\d+)\.?(?:([a-z])\.?)?")

Item = tuple[int, str]  # (number, letter), e.g. (5, "a"); the letter is "" for an item without one


@dataclass(frozen=True)
class _Place:
    part: int
    item: Item | None  # None for a field that names its part but no item


def field_location(form_field: FormField) -> str:
    """ "Part 2, Item Number 10.f." for the field, or less when its description doesn't name the part or item."""
    place = _place_of(form_field)
    if place is None:
        return f"Page {form_field.page}"
    if place.item is None:
        return f"Part {place.part}"
    number, letter = place.item
    return f"Part {place.part}, Item Number {number}." + (f"{letter}." if letter else "")


class FieldLocator:
    """Finds the fields of an official form at a place named in an issue, so the web page can point at them."""

    def __init__(self, official: OfficialForm):
        self._places = [(form_field.name, _place_of(form_field)) for form_field in official.fields
                        if not form_field.is_copy]

    def fields_at(self, location: str) -> tuple[str, ...]:
        """The field names at the location; none for a location the fields' descriptions can't place ("Page 3")."""
        match = _LOCATION.fullmatch(location)
        if match is None:
            return ()
        part, items = int(match.group(1)), match.group(2)
        if items is None:
            return tuple(name for name, place in self._places if place == _Place(part, None))
        first, _, last = items.partition(" - ")
        start, end = _item(first), _item(last or first)
        return tuple(name for name, place in self._places
                     if place and place.part == part and place.item and _within(place.item, start, end))


def _place_of(form_field: FormField) -> _Place | None:
    part = _PART.search(form_field.label)
    if not part:
        return None
    items = list(_ITEM.finditer(form_field.label, part.end()))
    if not items:
        return _Place(int(part.group(1)), None)
    number, letter = items[-1].groups()
    return _Place(int(part.group(1)), (int(number), (letter or "").lower()))


def _item(text: str) -> Item:
    match = _ITEM_IN_LOCATION.fullmatch(text.strip())
    if match is None:
        raise ValueError(f"Not an item number: {text!r}")
    return int(match.group(1)), match.group(2) or ""


def _within(item: Item, start: Item, end: Item) -> bool:
    """An end without a letter takes in all of that item's letters: "18. - 21." includes 21.a."""
    number, letter = item
    before_end = number < end[0] or (number == end[0] and (not end[1] or letter <= end[1]))
    return start <= item and before_end
