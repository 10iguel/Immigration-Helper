"""The checks for Form I-765, each tied to the instruction passage it comes from.

Field names come from the official fillable PDF (edition 08/21/25). Messages name the place on the form and what's
wrong, never the value the person typed, because issues are stored.

How strict each check is follows the instructions:
- an item every applicant answers is an error when empty;
- an item that may not apply is a warning when empty, because the instructions say: "If a question does not apply to
  you ... type or print "N/A" unless otherwise directed";
- an item marked "(if any)" isn't required, but what's typed in it must have the right format;
- items 28-31 are required only for the eligibility category they name.
"""
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from immigration_helper.review.filled_form import FilledForm, Severity, parse_form_date

Finding = tuple[Severity, str]


@dataclass(frozen=True)
class Rule:
    location: str
    instruction_phrase: str | None  # copied from the instructions; resolved to a citation when the reviewer starts
    check: Callable[[FilledForm], list[Finding]]


# Part 1
REASON = tuple(f"Page1[0].Part1_Checkbox[{n}]" for n in range(3))
# Part 2
FAMILY_NAME, GIVEN_NAME = "Page1[0].Line1a_FamilyName[0]", "Page1[0].Line1b_GivenName[0]"
MIDDLE_NAME = "Page1[0].Line1c_MiddleName[0]"
OTHER_NAMES = ("Page1[0].Line2a_FamilyName[0]", "Page1[0].Line2b_GivenName[0]", "Page1[0].Line2c_MiddleName[0]",
               "Page1[0].Line3a_FamilyName[0]", "Page1[0].Line3b_GivenName[0]", "Page1[0].Line3c_MiddleName[0]",
               "Page1[0].Line3a_FamilyName[1]", "Page1[0].Line3b_GivenName[1]", "Page1[0].Line3c_MiddleName[1]")
MAILING_ADDRESS = {
    "street number and name (5.b)": "Page2[0].Line4b_StreetNumberName[0]",
    "city or town (5.d)": "Page2[0].Pt2Line5_CityOrTown[0]",
    "state (5.e)": "Page2[0].Pt2Line5_State[0]",
    "ZIP code (5.f)": "Page2[0].Pt2Line5_ZipCode[0]",
}
SAME_ADDRESS_YES, SAME_ADDRESS_NO = "Page2[0].Part2Line5_Checkbox[1]", "Page2[0].Part2Line5_Checkbox[0]"
PHYSICAL_ADDRESS = {
    "street number and name (7.a)": "Page2[0].Pt2Line7_StreetNumberName[0]",
    "city or town (7.c)": "Page2[0].Pt2Line7_CityOrTown[0]",
    "state (7.d)": "Page2[0].Pt2Line7_State[0]",
    "ZIP code (7.e)": "Page2[0].Pt2Line7_ZipCode[0]",
}
A_NUMBER = "Page2[0].Line7_AlienNumber[0]"
USCIS_ACCOUNT_NUMBER = "Page2[0].Line8_ElisAccountNumber[0]"
SEX = tuple(f"Page2[0].Line9_Checkbox[{n}]" for n in range(2))
MARITAL_STATUS = tuple(f"Page2[0].Line10_Checkbox[{n}]" for n in range(4))
PREVIOUS_I765 = ("Page2[0].Line19_Checkbox[1]", "Page2[0].Line19_Checkbox[0]")  # yes, no
SSN = "Page2[0].Line12b_SSN[0]"
CITIZENSHIP = ("Page2[0].Line17a_CountryOfBirth[0]", "Page2[0].Line17b_CountryOfBirth[0]")  # 14.a, 14.b
CITY_OF_BIRTH, STATE_OF_BIRTH = "Page3[0].Line18a_CityTownOfBirth[0]", "Page3[0].Line18b_CityTownOfBirth[0]"
COUNTRY_OF_BIRTH = "Page3[0].Line18c_CountryOfBirth[0]"
DATE_OF_BIRTH = "Page3[0].Line19_DOB[0]"
I94_NUMBER = "Page3[0].Line20a_I94Number[0]"
PASSPORT, TRAVEL_DOCUMENT = "Page3[0].Line20b_Passport[0]", "Page3[0].Line20c_TravelDoc[0]"
DOCUMENT_COUNTRY, DOCUMENT_EXPIRES = "Page3[0].Line20d_CountryOfIssuance[0]", "Page3[0].Line20e_ExpDate[0]"
LAST_ARRIVAL_DATE, LAST_ARRIVAL_PLACE = "Page3[0].Line21_DateOfLastEntry[0]", "Page3[0].place_entry[0]"
STATUS_AT_LAST_ARRIVAL, CURRENT_STATUS = "Page3[0].Line23_StatusLastEntry[0]", "Page3[0].Line24_CurrentStatus[0]"
CATEGORY = tuple(f"Page3[0].#area[1].section_{n}[0]" for n in (1, 2, 3))
STEM_OPT = {
    "degree level and major (28.a)": "Page3[0].Line27a_Degree[0]",
    "employer's name as listed in E-Verify (28.b)": "Page3[0].Line27b_Everify[0]",
    "E-Verify identification number (28.c)": "Page3[0].Line27c_EverifyIDNumber[0]",
}
H1B_SPOUSE_RECEIPT = "Page3[0].Line28_ReceiptNumber[0]"
ARRESTED_C8 = ("Page3[0].PtLine29_YesNo[0]", "Page3[0].PtLine29_YesNo[1]")
I140_RECEIPT = "Page3[0].Line18a_Receipt[0].Line30a_ReceiptNumber[0]"
ARRESTED_C35_C36 = ("Page3[0].PtLine30b_YesNo[0]", "Page3[0].PtLine30b_YesNo[1]")
# Part 3 (and the interpreter's name from Part 4)
READ_IT_MYSELF, INTERPRETER_READ_IT = "Page4[0].Pt3Line1Checkbox[1]", "Page4[0].Pt3Line1Checkbox[0]"
INTERPRETER_LANGUAGE = "Page4[0].Pt3Line1b_Language[0]"
INTERPRETER_NAME = {
    "interpreter's family name (Part 4, 1.a)": "Page4[0].Pt4Line1a_InterpreterFamilyName[0]",
    "interpreter's given name (Part 4, 1.b)": "Page4[0].Pt4Line1b_InterpreterGivenName[0]",
}
USED_PREPARER, PREPARER_NAME = "Page4[0].Part3_Checkbox[0]", "Page4[0].Pt3Line2_RepresentativeName[0]"
DAYTIME_PHONE = "Page4[0].Pt3Line3_DaytimePhoneNumber1[0]"
MOBILE_PHONE, EMAIL = "Page4[0].Pt3Line4_MobileNumber1[0]", "Page4[0].Pt3Line5_Email[0]"
SIGNATURE, SIGNATURE_DATE = "Page4[0].Pt3Line7a_Signature[0]", "Page4[0].Pt3Line7b_DateofSignature[0]"

_PART_3_STATEMENT = "Select the appropriate box to indicate whether you read this application yourself"


def i765_rules(current_edition: date, today: Callable[[], date] = date.today) -> list[Rule]:
    return [
        Rule("Form edition", None, lambda form: _edition(form, current_edition)),
        Rule("Part 1, Item Number 1", "You must select one Item Number that best describes your reason for applying",
             lambda form: _exactly_one(form, REASON, "Select exactly one reason for applying")),
        Rule("Part 2, Item Numbers 1.a. - 1.b.", "Provide your full legal name as shown on your birth certificate",
             lambda form: _required(form, {"family name (1.a)": FAMILY_NAME, "given name (1.b)": GIVEN_NAME})),
        Rule("Part 2, Item Numbers 2.a. - 4.c.", "Provide all other names you have ever used", _other_names),
        Rule("Part 2, Item Numbers 5.a. - 5.f.", "You must provide a valid mailing address in the United States",
             lambda form: _address(form, MAILING_ADDRESS, "mailing address")),
        Rule("Part 2, Item Number 6", "Provide your physical address if it is different from your mailing address",
             lambda form: _exactly_one(form, (SAME_ADDRESS_YES, SAME_ADDRESS_NO),
                                       "Select Yes or No for whether your mailing address is also your physical "
                                       "address")),
        Rule("Part 2, Item Numbers 7.a. - 7.e.",
             "Provide your physical address if it is different from your mailing address", _physical_address),
        Rule("Part 2, Item Number 8", 'If you do not have an A-Number, type or print "N/A."', _a_number),
        Rule("Part 2, Item Number 10", "Indicate whether you are male or female",
             lambda form: _exactly_one(form, SEX, "Select one box for sex")),
        Rule("Part 2, Item Number 11", "Select the box that describes the marital status",
             lambda form: _exactly_one(form, MARITAL_STATUS, "Select one box for marital status")),
        Rule("Part 2, Item Number 12", "If you have applied for employment authorization in the past, select",
             lambda form: _exactly_one(form, PREVIOUS_I765, "Select Yes or No for whether you filed Form I-765 "
                                                             "before")),
        Rule("Part 2, Item Numbers 14.a. - 14.b.",
             "Provide the name of the country where you are a citizen and/or national", _citizenship),
        Rule("Part 2, Item Numbers 15.a. - 15.c.",
             "Enter the name of the city, town, or village; state or province; and country where you were born",
             _place_of_birth),
        Rule("Part 2, Item Number 16", "Enter your date of birth in mm/dd/yyyy format",
             lambda form: _date_of_birth(form, today())),
        Rule("Part 2, Item Number 17", "provide your Form I-94 number and date that your authorized period of stay",
             lambda form: _not_applicable_reminder(form, (I94_NUMBER,), "The Form I-94 number is empty",
                                                   "CBP or USCIS never issued you a Form I-94")),
        Rule("Part 2, Item Numbers 18. - 21.",
             "If you used a passport or travel document to travel to the United States, enter the passport",
             _travel_document),
        Rule("Part 2, Item Number 22", "Provide the date on which you last entered the United States",
             lambda form: _last_arrival_date(form, today())),
        Rule("Part 2, Item Number 23", "Provide the location where you last entered the United States",
             lambda form: _required(form, {"place of your last arrival": LAST_ARRIVAL_PLACE})),
        Rule("Part 2, Item Number 24", "Provide the letter and number that correlates with your status",
             lambda form: _required(form, {'immigration status at your last arrival (for example "B-2 visitor" or '
                                           '"no status")': STATUS_AT_LAST_ARRIVAL})),
        Rule("Part 2, Item Number 25", "Provide your current immigration status",
             lambda form: _required(form, {'current immigration status (for example "F-1 student" or "no status")':
                                           CURRENT_STATUS})),
        Rule("Part 2, Item Number 27", "Find your eligibility category, and enter it in the space provided",
             _eligibility_category),
        Rule("Part 2, Item Number 28", "If you entered eligibility category (c)(3)(C) in Item Number 27., provide",
             lambda form: _for_category(form, ("c", "3", "c"), lambda: _required(form, STEM_OPT))),
        Rule("Part 2, Item Number 29", "provide the receipt number of your spouse's most recent Form I-797 Notice",
             lambda form: _for_category(form, ("c", "26", ""), lambda: _required(
                 form, {"receipt number of your spouse's Form I-797 Notice for Form I-129": H1B_SPOUSE_RECEIPT}))),
        Rule("Part 2, Item Number 30", "If you entered the eligibility category (c)(8) in Item Number 27., provide",
             lambda form: _for_category(form, ("c", "8", ""), lambda: _exactly_one(
                 form, ARRESTED_C8, "Select Yes or No for whether you have ever been arrested or convicted"))),
        Rule("Part 2, Item Numbers 31.a. - 31.b.",
             "If you entered the eligibility category (c)(35) or (c)(36) in Item Number 27.", _c35_c36),
        Rule("Part 3, Item Numbers 1.a. - 2.", _PART_3_STATEMENT, _applicant_statement),
        Rule("Part 3, Item Number 3", "provide your daytime telephone number", _daytime_phone),
        Rule("Part 3, Item Numbers 4. - 5.", "mobile telephone number (if any), and email address (if any)",
             _mobile_and_email),
        Rule("Part 3, Item Numbers 7.a. - 7.b.", "A stamped or typewritten name in place of a signature is not acceptable",
             lambda form: _signature(form, today())),
    ]


# Shared checks -------------------------------------------------------------------------------------------------------

def _required(form: FilledForm, labeled: dict[str, str]) -> list[Finding]:
    """One error naming every empty field among ``labeled`` ({label: field name})."""
    missing = [label for label, name in labeled.items() if not form.text(name)]
    if not missing:
        return []
    return [(Severity.ERROR, f"The {' and the '.join(missing)} {'is' if len(missing) == 1 else 'are'} empty.")]


def _exactly_one(form: FilledForm, boxes: tuple[str, ...], instruction: str) -> list[Finding]:
    count = len(form.selected(boxes))
    if count == 1:
        return []
    return [(Severity.ERROR, f"{instruction}: none is selected." if count == 0
             else f"{instruction}: {count} are selected.")]


def _not_applicable_reminder(form: FilledForm, names: tuple[str, ...], what: str, when: str) -> list[Finding]:
    """A warning when all of ``names`` are empty: the item may not apply, but then the form asks for "N/A"."""
    if any(form.text(name) for name in names):
        return []
    return [(Severity.WARNING, f'{what}. If {when}, type "N/A".')]


def _is_not_applicable(text: str) -> bool:
    return text.upper() in ("N/A", "NA", "NONE")


def _address(form: FilledForm, labeled: dict[str, str], which: str) -> list[Finding]:
    findings = [(Severity.ERROR, f"The {which} {label} is empty.") for label, name in labeled.items()
                if not form.text(name)]
    zip_label = next(label for label in labeled if label.startswith("ZIP"))
    zip_code = form.text(labeled[zip_label])
    if zip_code and not re.fullmatch(r"\d{5}", zip_code):
        findings.append((Severity.ERROR, f"The {which} {zip_label} should be 5 digits."))
    return findings


def _date_problem(text: str, what: str, today: date | None = None) -> list[Finding]:
    """An error if ``text`` isn't a real mm/dd/yyyy date, or (when ``today`` is given) if it's in the future."""
    when = parse_form_date(text)
    if when is None:
        return [(Severity.ERROR, f"The {what} isn't a real date in mm/dd/yyyy format (for example 10/05/1967).")]
    if today and when > today:
        return [(Severity.ERROR, f"The {what} is in the future. Check the year.")]
    return []


def _is_phone(text: str) -> bool:
    return re.fullmatch(r"\d{10}", re.sub(r"[\s()\-.]", "", text)) is not None


def _category(form: FilledForm) -> tuple[str, str, str]:
    """The eligibility category as (letter, number, sub-letter), lowercase and without brackets: (c)(3)(C) is
    ("c", "3", "c")."""
    letter, number, sub = (form.text(name).strip("()").lower() for name in CATEGORY)
    return letter, number, sub


def _for_category(form: FilledForm, category: tuple[str, str, str], check: Callable[[], list[Finding]]) -> list[Finding]:
    return check() if _category(form) == category else []


# The checks of single items ------------------------------------------------------------------------------------------

def _edition(form: FilledForm, current: date) -> list[Finding]:
    if form.edition == current:
        return []
    return [(Severity.WARNING, f"This is the {form.edition:%m/%d/%y} edition of the form, but ClearPath checks the "
                               f"{current:%m/%d/%y} edition. Make sure you use the edition USCIS currently accepts "
                               "(uscis.gov/i-765).")]


def _other_names(form: FilledForm) -> list[Finding]:
    return _not_applicable_reminder(
        form, OTHER_NAMES, "No other names are listed. The instructions ask for every other name you have ever used, "
                           "including a maiden name, nicknames and aliases, with evidence such as a marriage "
                           "certificate", "you have never used another name")


def _physical_address(form: FilledForm) -> list[Finding]:
    if not form.selected((SAME_ADDRESS_NO,)):
        return []
    findings = _address(form, PHYSICAL_ADDRESS, "physical address")
    return [(severity, f"You answered No to Item 6, so: {message[0].lower()}{message[1:]}")
            for severity, message in findings]


def _a_number(form: FilledForm) -> list[Finding]:
    value = form.text(A_NUMBER)
    if not value:
        return [(Severity.WARNING, 'The A-Number is empty. If you don\'t have one, the instructions say to type "N/A".')]
    if _is_not_applicable(value) or re.fullmatch(r"\d{9}", value):
        return []
    return [(Severity.ERROR, "The A-Number should be 9 digits (the form asks for a 9-digit number), or \"N/A\" if you "
                             "don't have one.")]


def _citizenship(form: FilledForm) -> list[Finding]:
    if any(form.text(name) for name in CITIZENSHIP):
        return []
    return [(Severity.ERROR, "Your country of citizenship or nationality (14.a) is empty. If you aren't a citizen of "
                             'any country, type "stateless" and explain in Part 6.')]


def _place_of_birth(form: FilledForm) -> list[Finding]:
    return _required(form, {"city, town or village of birth (15.a)": CITY_OF_BIRTH,
                             "country of birth (15.c)": COUNTRY_OF_BIRTH}) + _not_applicable_reminder(
        form, (STATE_OF_BIRTH,), "The state or province of birth (15.b) is empty",
        "the place where you were born has no state or province")


def _date_of_birth(form: FilledForm, today: date) -> list[Finding]:
    value = form.text(DATE_OF_BIRTH)
    if not value:
        return [(Severity.ERROR, "The date of birth is empty.")]
    born = parse_form_date(value)
    if born is None:
        return [(Severity.ERROR, "The date of birth isn't a real date in mm/dd/yyyy format (for example 10/05/1967).")]
    if not date(1900, 1, 1) <= born < today:
        return [(Severity.ERROR, "The date of birth is in the future or too far in the past. Check the year.")]
    return []


def _travel_document(form: FilledForm) -> list[Finding]:
    documents = [form.text(name) for name in (PASSPORT, TRAVEL_DOCUMENT)]
    if not any(documents):
        return [(Severity.WARNING, "The passport and travel document numbers (18-19) are empty. If you traveled to "
                                   "the United States with one, enter it even if it has expired; if not, type "
                                   '"N/A".')]
    if all(not text or _is_not_applicable(text) for text in documents):
        return []
    findings = _required(form, {"country that issued your passport or travel document (20)": DOCUMENT_COUNTRY,
                                "expiration date of your passport or travel document (21)": DOCUMENT_EXPIRES})
    expires = form.text(DOCUMENT_EXPIRES)
    if expires:  # an expired document is fine here, so a future date isn't a mistake
        findings += _date_problem(expires, "expiration date of your passport or travel document (21)")
    return findings


def _last_arrival_date(form: FilledForm, today: date) -> list[Finding]:
    value = form.text(LAST_ARRIVAL_DATE)
    if not value:
        return [(Severity.ERROR, "The date of your last arrival in the United States is empty.")]
    return _date_problem(value, "date of your last arrival in the United States", today)


def _eligibility_category(form: FilledForm) -> list[Finding]:
    letter, number, sub = _category(form)
    if not letter and not number:
        return [(Severity.ERROR, "The eligibility category is empty. Find yours in the Who May File section, e.g. "
                                 "(c)(9).")]
    if letter not in ("a", "c") or not number.isdigit() or (sub and not sub.isalnum()):
        return [(Severity.ERROR, "The eligibility category doesn't look like a category from the instructions, which "
                                 "look like (a)(12), (c)(9) or (c)(3)(C).")]
    return []


def _c35_c36(form: FilledForm) -> list[Finding]:
    if _category(form) not in (("c", "35", ""), ("c", "36", "")):
        return []
    return _required(form, {"receipt number of the Form I-797 Notice for Form I-140 (31.a)": I140_RECEIPT}) + \
        _exactly_one(form, ARRESTED_C35_C36, "Select Yes or No for whether you have ever been arrested or convicted "
                                             "(31.b)")


def _applicant_statement(form: FilledForm) -> list[Finding]:
    findings = _exactly_one(form, (READ_IT_MYSELF, INTERPRETER_READ_IT),
                            "Select 1.a (you read and understand English) or 1.b (an interpreter read it to you)")
    if not findings and form.selected((INTERPRETER_READ_IT,)):  # only when 1.b is the one answer
        findings += _required(form, {"language you are fluent in (1.b)": INTERPRETER_LANGUAGE, **INTERPRETER_NAME})
    if form.selected((USED_PREPARER,)):
        findings += _required(form, {"preparer's name (2)": PREPARER_NAME})
    return findings


def _daytime_phone(form: FilledForm) -> list[Finding]:
    value = form.text(DAYTIME_PHONE)
    if not value:
        return [(Severity.ERROR, "The daytime telephone number is empty.")]
    if not _is_phone(value):
        return [(Severity.ERROR, "The daytime telephone number should be 10 digits.")]
    return []


def _mobile_and_email(form: FilledForm) -> list[Finding]:
    """Both are "(if any)", so empty is fine; what's typed must look right."""
    findings: list[Finding] = []
    mobile, email = form.text(MOBILE_PHONE), form.text(EMAIL)
    if mobile and not _is_not_applicable(mobile) and not _is_phone(mobile):
        findings.append((Severity.ERROR, "The mobile telephone number (4) should be 10 digits."))
    if email and not _is_not_applicable(email) and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        findings.append((Severity.ERROR, "The email address (5) doesn't look like an email address."))
    return findings


def _signature(form: FilledForm, today: date) -> list[Finding]:
    findings: list[Finding] = []
    if form.text(SIGNATURE):
        findings.append((Severity.ERROR, "Something is typed in the signature box. Print the form and sign it by hand; "
                                         "a typed name isn't accepted."))
    value = form.text(SIGNATURE_DATE)
    if not value:
        findings.append((Severity.WARNING, "The signature and its date are empty. Remember to sign and date Part 3 by "
                                           "hand after you print the form."))
    else:
        signed = parse_form_date(value)
        if signed is None or signed > today:
            findings.append((Severity.ERROR, "The date of signature isn't a real date in mm/dd/yyyy format, or it's "
                                             "in the future."))
    return findings
