"""A user's saved personal details ("My details"), reused to fill in forms.

These are the most sensitive values in ClearPath (SSN, A-Number, date of birth). In this course project they are
stored as plain values and only FAKE data is used; encrypting them is planned (README, "My details").
Error messages name the field and what's wrong, never the value typed.
"""
import re
from collections.abc import Mapping
from dataclasses import dataclass, fields
from datetime import date
from typing import ClassVar

from immigration_helper.accounts.models import EmailAddress

MAX_TEXT_LENGTH = 100
_SEPARATORS = re.compile(r"[\s\-().]")

# The states and territories in the I-765's own State list (Part 2, Item 5.e).
US_STATES = frozenset(
    "AA AE AK AL AP AR AS AZ CA CO CT DC DE FL FM GA GU HI IA ID IL IN KS KY LA MA MD ME MH MI MN MO MP MS MT NC ND "
    "NE NH NJ NM NV NY OH OK OR PA PR PW RI SC SD TN TX UT VA VI VT WA WI WV WY".split()
)


@dataclass(frozen=True)
class _DigitString:
    """A number with a fixed count of digits. Spaces, dashes, dots and brackets people type are removed."""
    value: str
    DIGITS: ClassVar[int]
    LABEL: ClassVar[str]
    PREFIX: ClassVar[str] = ""  # a letter some people type in front, e.g. "A" in "A-123-456-789"

    def __post_init__(self) -> None:
        digits = _SEPARATORS.sub("", self.value).upper().removeprefix(self.PREFIX)
        if not re.fullmatch(rf"\d{{{self.DIGITS}}}", digits):
            raise ValueError(f"The {self.LABEL} should be {self.DIGITS} digits.")
        object.__setattr__(self, "value", digits)

    def __str__(self) -> str:
        return self.value


class ANumber(_DigitString):
    DIGITS, LABEL, PREFIX = 9, "A-Number", "A"


class UscisAccountNumber(_DigitString):
    DIGITS, LABEL = 12, "USCIS Online Account Number"


class SocialSecurityNumber(_DigitString):
    DIGITS, LABEL = 9, "Social Security number"


class PhoneNumber(_DigitString):
    DIGITS, LABEL = 10, "daytime phone number"


class MobilePhoneNumber(PhoneNumber):
    LABEL = "mobile phone number"


class ZipCode(_DigitString):
    DIGITS, LABEL = 5, "ZIP code"


@dataclass(frozen=True)
class UsState:
    value: str

    def __post_init__(self) -> None:
        code = self.value.strip().upper()
        if code not in US_STATES:
            raise ValueError("The state should be a U.S. state or territory code, like UT.")
        object.__setattr__(self, "value", code)

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, repr=False)  # no repr, so the values can't end up in a log or a traceback
class Profile:
    """Every detail is optional: users save what they have. Text is trimmed, and empty text becomes None."""
    family_name: str | None = None
    given_name: str | None = None
    middle_name: str | None = None
    a_number: ANumber | None = None
    uscis_account_number: UscisAccountNumber | None = None
    ssn: SocialSecurityNumber | None = None
    date_of_birth: date | None = None
    city_of_birth: str | None = None
    state_of_birth: str | None = None
    country_of_birth: str | None = None
    country_of_citizenship: str | None = None
    daytime_phone: PhoneNumber | None = None
    mobile_phone: MobilePhoneNumber | None = None
    email: EmailAddress | None = None
    street: str | None = None
    city: str | None = None
    state: UsState | None = None
    zip_code: ZipCode | None = None

    # How each typed detail is read from text; the others are plain text.
    _PARSERS: ClassVar[dict] = {
        "a_number": ANumber, "uscis_account_number": UscisAccountNumber, "ssn": SocialSecurityNumber,
        "daytime_phone": PhoneNumber, "mobile_phone": MobilePhoneNumber, "email": EmailAddress, "state": UsState,
        "zip_code": ZipCode,
    }
    _LABELS: ClassVar[dict[str, str]] = {
        "family_name": "family name", "given_name": "given name", "middle_name": "middle name",
        "city_of_birth": "city of birth", "state_of_birth": "state or province of birth",
        "country_of_birth": "country of birth", "country_of_citizenship": "country of citizenship", "street": "street",
        "city": "city",
    }

    def __post_init__(self) -> None:
        for name, label in self._LABELS.items():
            text = (getattr(self, name) or "").strip() or None
            if text and len(text) > MAX_TEXT_LENGTH:
                raise ValueError(f"The {label} should be {MAX_TEXT_LENGTH} characters or fewer.")
            object.__setattr__(self, name, text)
        if self.date_of_birth and not date(1900, 1, 1) <= self.date_of_birth < date.today():
            raise ValueError("The date of birth should be in the past. Check the year.")

    @classmethod
    def parse(cls, raw: Mapping[str, str | date | None]) -> "Profile":
        """Builds a profile from text (the API's JSON or a database row). The date of birth is a date or
        yyyy-mm-dd text. Raises ValueError, with a message for the user, for a value in the wrong format."""
        unknown = raw.keys() - {field.name for field in fields(cls)}
        if unknown:
            raise ValueError(f"Unknown details: {', '.join(sorted(unknown))}.")
        values = {}
        for name, value in raw.items():
            if isinstance(value, str):
                value = value.strip() or None
            if value is not None and name in cls._PARSERS:
                value = cls._PARSERS[name](value)
            elif value is not None and name == "date_of_birth":
                value = _parse_date(value)
            values[name] = value
        return cls(**values)

    def as_text(self) -> dict[str, str | None]:
        """Every detail as text (the date of birth as yyyy-mm-dd), or None when it isn't saved."""
        return {name: None if value is None else (value.isoformat() if isinstance(value, date) else str(value))
                for name, value in ((field.name, getattr(self, field.name)) for field in fields(self))}

    def is_empty(self) -> bool:
        return all(getattr(self, field.name) is None for field in fields(self))


def _parse_date(value: str | date) -> date:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError("The date of birth isn't a real date.") from error
