"""A user's saved personal details ("My details"), reused to fill in forms.

These are the most sensitive values in ClearPath (SSN, A-Number, date of birth). In this course project they are
stored as plain values and only FAKE data is used; encrypting them is planned (README, "My details").
Error messages name the field and what's wrong, never the value typed.
"""
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, fields
from datetime import date
from enum import StrEnum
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


@dataclass(frozen=True)
class I94Number:
    """The Form I-94 Arrival-Departure Record number: 11 digits, or 9 digits, a letter and a digit."""
    value: str

    def __post_init__(self) -> None:
        text = _SEPARATORS.sub("", self.value).upper()
        if not re.fullmatch(r"\d{9}[A-Z\d]\d", text):
            raise ValueError("The I-94 number should be 11 characters, like 12345678901 or 123456789A1.")
        object.__setattr__(self, "value", text)

    def __str__(self) -> str:
        return self.value


_CATEGORY = re.compile(r"\(?([ac])\)?\s*\(?(\d{1,2})\)?\s*(?:\(?([a-z]{1,3})\)?)?", re.IGNORECASE)


@dataclass(frozen=True)
class EligibilityCategory:
    """The Form I-765 eligibility category, written like (c)(9), (a)(12) or (c)(17)(iii)."""
    value: str

    def __post_init__(self) -> None:
        match = _CATEGORY.fullmatch(self.value.strip())
        if match is None:
            raise ValueError("The eligibility category should look like (c)(9) or (a)(12).")
        letter, number, sub = match.groups()
        object.__setattr__(self, "value", f"({letter.lower()})({number})" + (f"({sub})" if sub else ""))

    @property
    def parts(self) -> tuple[str, str, str]:
        """The letter, number and sub-letter without brackets, e.g. ("c", "17", "iii") or ("c", "9", "")."""
        letter, number, sub = _CATEGORY.fullmatch(self.value).groups()
        return letter, number, sub or ""

    def __str__(self) -> str:
        return self.value


class Sex(StrEnum):
    FEMALE = "female"
    MALE = "male"


class MaritalStatus(StrEnum):
    SINGLE = "single"
    MARRIED = "married"
    DIVORCED = "divorced"
    WIDOWED = "widowed"
    SEPARATED = "separated"
    ANNULLED = "annulled"


class Relative(StrEnum):
    """Who a Form I-130 petition is for."""
    SPOUSE = "spouse"
    PARENT = "parent"
    SIBLING = "sibling"
    CHILD = "child"


class PetitionerStatus(StrEnum):
    US_CITIZEN = "us_citizen"
    PERMANENT_RESIDENT = "permanent_resident"


class ApplicationReason(StrEnum):
    """Form I-765, Part 1."""
    INITIAL = "initial"
    REPLACEMENT = "replacement"
    RENEWAL = "renewal"


class FormReader(StrEnum):
    """Who read the form to the applicant: they read English themselves, or an interpreter read it to them."""
    MYSELF = "myself"
    INTERPRETER = "interpreter"


class FormPreparer(StrEnum):
    """Who filled in the form: the applicant, or a preparer using the applicant's information."""
    MYSELF = "myself"
    PREPARER = "preparer"


class YesNo(StrEnum):
    YES = "yes"
    NO = "no"


def _labeled(number: type[_DigitString], label: str) -> type[_DigitString]:
    """The same number, with errors naming which one it is, e.g. "The interpreter's ZIP code should be 5 digits"."""
    name = re.sub(r"[^A-Za-z]", "", label.title()) + number.__name__
    return type(name, (number,), {"LABEL": label})


_HELPERS = ("interpreter", "preparer")  # people who helped with the form; the same details are kept for each


def _choice(choices: type[StrEnum], label: str) -> Callable[[str], StrEnum]:
    values = [choice.value for choice in choices]

    def parse(text: str) -> StrEnum:
        if text.lower() not in values:
            raise ValueError(f"The {label} should be one of: {', '.join(values)}.")
        return choices(text.lower())
    return parse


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
    mailing_is_physical: YesNo | None = None
    physical_street: str | None = None
    physical_city: str | None = None
    physical_state: UsState | None = None
    physical_zip_code: ZipCode | None = None
    used_other_names: YesNo | None = None
    other_family_name: str | None = None
    other_given_name: str | None = None
    other_middle_name: str | None = None
    filed_i765_before: YesNo | None = None
    sex: Sex | None = None
    marital_status: MaritalStatus | None = None
    i94_number: I94Number | None = None
    passport_number: str | None = None
    passport_country: str | None = None
    passport_expiration: date | None = None
    last_arrival_date: date | None = None
    last_arrival_city: str | None = None
    last_arrival_state: UsState | None = None
    status_at_last_arrival: str | None = None
    current_status: str | None = None
    eligibility_category: EligibilityCategory | None = None
    filing_for: Relative | None = None
    petitioner_status: PetitionerStatus | None = None
    reason_for_applying: ApplicationReason | None = None
    form_reader: FormReader | None = None
    interpreter_language: str | None = None
    prepared_by: FormPreparer | None = None
    interpreter_family_name: str | None = None
    interpreter_given_name: str | None = None
    interpreter_business: str | None = None
    interpreter_street: str | None = None
    interpreter_city: str | None = None
    interpreter_state: UsState | None = None
    interpreter_zip_code: ZipCode | None = None
    interpreter_phone: PhoneNumber | None = None
    interpreter_email: EmailAddress | None = None
    preparer_family_name: str | None = None
    preparer_given_name: str | None = None
    preparer_business: str | None = None
    preparer_street: str | None = None
    preparer_city: str | None = None
    preparer_state: UsState | None = None
    preparer_zip_code: ZipCode | None = None
    preparer_phone: PhoneNumber | None = None
    preparer_email: EmailAddress | None = None

    # How each typed detail is read from text; the others are plain text.
    _PARSERS: ClassVar[dict] = {
        "a_number": ANumber, "uscis_account_number": UscisAccountNumber, "ssn": SocialSecurityNumber,
        "daytime_phone": PhoneNumber, "mobile_phone": MobilePhoneNumber, "email": EmailAddress, "state": UsState,
        "zip_code": ZipCode, "i94_number": I94Number, "last_arrival_state": UsState,
        "eligibility_category": EligibilityCategory, "sex": _choice(Sex, "sex"),
        "marital_status": _choice(MaritalStatus, "marital status"),
        "filing_for": _choice(Relative, "relative you're filing for"),
        "petitioner_status": _choice(PetitionerStatus, "petitioner's status"),
        "reason_for_applying": _choice(ApplicationReason, "reason for applying"),
        "form_reader": _choice(FormReader, "answer to who read the form"),
        "prepared_by": _choice(FormPreparer, "answer to who filled in the form"),
        "mailing_is_physical": _choice(YesNo, "answer to whether your mailing address is your physical address"),
        "physical_state": UsState, "physical_zip_code": _labeled(ZipCode, "physical address's ZIP code"),
        "used_other_names": _choice(YesNo, "answer to whether you used other names"),
        "filed_i765_before": _choice(YesNo, "answer to whether you filed Form I-765 before"),
        **{f"{role}_{name}": parser for role in _HELPERS for name, parser in (
            ("state", UsState), ("zip_code", _labeled(ZipCode, f"{role}'s ZIP code")),
            ("phone", _labeled(PhoneNumber, f"{role}'s daytime phone number")), ("email", EmailAddress))},
    }
    _DATES: ClassVar[dict[str, str]] = {
        "date_of_birth": "date of birth", "passport_expiration": "passport expiration date",
        "last_arrival_date": "date of your last arrival",
    }
    _LABELS: ClassVar[dict[str, str]] = {
        "family_name": "family name", "given_name": "given name", "middle_name": "middle name",
        "city_of_birth": "city of birth", "state_of_birth": "state or province of birth",
        "country_of_birth": "country of birth", "country_of_citizenship": "country of citizenship", "street": "street",
        "city": "city", "passport_number": "passport number", "passport_country": "country that issued your passport",
        "last_arrival_city": "city of your last arrival", "status_at_last_arrival": "status at your last arrival",
        "current_status": "current immigration status", "interpreter_language": "interpreter's language",
        "physical_street": "physical address's street", "physical_city": "physical address's city",
        "other_family_name": "other family name", "other_given_name": "other given name",
        "other_middle_name": "other middle name",
        **{f"{role}_{name}": f"{role}'s {label}" for role in _HELPERS for name, label in (
            ("family_name", "family name"), ("given_name", "given name"), ("business", "business or organization"),
            ("street", "street"), ("city", "city"))},
    }

    def __post_init__(self) -> None:
        for name, label in self._LABELS.items():
            text = (getattr(self, name) or "").strip() or None
            if text and len(text) > MAX_TEXT_LENGTH:
                raise ValueError(f"The {label} should be {MAX_TEXT_LENGTH} characters or fewer.")
            object.__setattr__(self, name, text)
        for name in ("date_of_birth", "last_arrival_date"):
            when = getattr(self, name)
            if when and not date(1900, 1, 1) <= when <= date.today():
                raise ValueError(f"The {self._DATES[name]} should be in the past. Check the year.")

    @classmethod
    def parse(cls, raw: Mapping[str, str | date | None]) -> "Profile":
        """Builds a profile from text (the API's JSON or a database row). Dates are dates or yyyy-mm-dd text.
        Raises ValueError, with a message for the user, for a value in the wrong format."""
        unknown = raw.keys() - {field.name for field in fields(cls)}
        if unknown:
            raise ValueError(f"Unknown details: {', '.join(sorted(unknown))}.")
        values = {}
        for name, value in raw.items():
            if isinstance(value, str):
                value = value.strip() or None
            if value is not None and name in cls._PARSERS:
                value = cls._PARSERS[name](value)
            elif value is not None and name in cls._DATES:
                value = _parse_date(value, cls._DATES[name])
            values[name] = value
        return cls(**values)

    def as_text(self) -> dict[str, str | None]:
        """Every detail as text (dates as yyyy-mm-dd), or None when it isn't saved."""
        return {name: None if value is None else (value.isoformat() if isinstance(value, date) else str(value))
                for name, value in ((field.name, getattr(self, field.name)) for field in fields(self))}

    def is_empty(self) -> bool:
        return all(getattr(self, field.name) is None for field in fields(self))


def _parse_date(value: str | date, label: str) -> date:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"The {label} isn't a real date.") from error
