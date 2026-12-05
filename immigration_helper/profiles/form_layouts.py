"""Where each saved detail goes on each form ClearPath can fill in.

The field names are the ones USCIS gave the fields of the blank forms in data/forms. ProfileService checks at startup
that every one of them is in its blank form, so a new edition that renames a field fails loudly, not silently.
Which details a form uses comes from here too, so My details only asks for what the chosen forms need.
"""
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Protocol

from immigration_helper.models import FormId
from immigration_helper.profiles.models import (
    ApplicationReason,
    EligibilityCategory,
    FormPreparer,
    FormReader,
    MaritalStatus,
    PetitionerStatus,
    Profile,
    Relative,
    Sex,
    YesNo,
)
from immigration_helper.review import i765_rules as i765


@dataclass
class FormValues:
    """What to type into a blank form: text by field name, and the checkboxes to select."""
    text: dict[str, str] = field(default_factory=dict)
    checked: set[str] = field(default_factory=set)


class Placement(Protocol):
    """Where one or more details go on a form."""

    @property
    def details(self) -> tuple[str, ...]: ...

    @property
    def field_names(self) -> tuple[str, ...]: ...

    def fill(self, profile: Profile, values: FormValues) -> None:
        """Adds the details to ``values``; details that aren't saved are left out."""


@dataclass(frozen=True)
class Text:
    detail: str
    field_name: str

    @property
    def details(self) -> tuple[str, ...]:
        return (self.detail,)

    @property
    def field_names(self) -> tuple[str, ...]:
        return (self.field_name,)

    def fill(self, profile: Profile, values: FormValues) -> None:
        value = getattr(profile, self.detail)
        if value is not None:
            values.text[self.field_name] = f"{value:%m/%d/%Y}" if isinstance(value, date) else str(value)


@dataclass(frozen=True)
class Boxes:
    """A choice such as sex or marital status: one checkbox per option. Options the form lacks select nothing."""
    detail: str
    boxes: Mapping[StrEnum, str]

    @property
    def details(self) -> tuple[str, ...]:
        return (self.detail,)

    @property
    def field_names(self) -> tuple[str, ...]:
        return tuple(self.boxes.values())

    def fill(self, profile: Profile, values: FormValues) -> None:
        choice = getattr(profile, self.detail)
        if choice in self.boxes:
            values.checked.add(self.boxes[choice])


@dataclass(frozen=True)
class Joined:
    """Several details in one field, e.g. "Miami, FL" for a place of arrival."""
    detail_names: tuple[str, ...]
    field_name: str
    separator: str = ", "

    @property
    def details(self) -> tuple[str, ...]:
        return self.detail_names

    @property
    def field_names(self) -> tuple[str, ...]:
        return (self.field_name,)

    def fill(self, profile: Profile, values: FormValues) -> None:
        parts = [str(value) for value in (getattr(profile, name) for name in self.detail_names) if value is not None]
        if parts:
            values.text[self.field_name] = self.separator.join(parts)


@dataclass(frozen=True)
class CategoryBoxes:
    """The I-765 eligibility category, split into its three boxes: (c)(17)(iii) is "c", "17" and "iii"."""
    detail: str
    boxes: tuple[str, str, str]

    @property
    def details(self) -> tuple[str, ...]:
        return (self.detail,)

    @property
    def field_names(self) -> tuple[str, ...]:
        return self.boxes

    def fill(self, profile: Profile, values: FormValues) -> None:
        category: EligibilityCategory | None = getattr(profile, self.detail)
        if category is not None:
            values.text.update(zip(self.boxes, category.parts))


@dataclass(frozen=True)
class Fixed:
    """The same text whenever the placement is used, e.g. "N/A" when there are no other names."""
    field_name: str
    text: str

    @property
    def details(self) -> tuple[str, ...]:
        return ()

    @property
    def field_names(self) -> tuple[str, ...]:
        return (self.field_name,)

    def fill(self, profile: Profile, values: FormValues) -> None:
        values.text[self.field_name] = self.text


@dataclass(frozen=True)
class Only:
    """Details filled in only when a choice has one of ``answers`` (None: not answered), e.g. the interpreter's
    details only when an interpreter read the form. Saved details that don't apply any more stay saved but are left
    off the form."""
    detail: str
    answers: tuple[StrEnum | None, ...]
    placements: tuple[Placement, ...]

    @property
    def details(self) -> tuple[str, ...]:
        return (self.detail, *(detail for placement in self.placements for detail in placement.details))

    @property
    def field_names(self) -> tuple[str, ...]:
        return tuple(name for placement in self.placements for name in placement.field_names)

    def fill(self, profile: Profile, values: FormValues) -> None:
        if getattr(profile, self.detail) in self.answers:
            for placement in self.placements:
                placement.fill(profile, values)


@dataclass(frozen=True)
class FormLayout:
    form: FormId
    title: str
    placements: tuple[Placement, ...]
    note: str | None = None  # shown when the form is chosen, e.g. whose details go where

    @property
    def details(self) -> frozenset[str]:
        return frozenset(detail for placement in self.placements for detail in placement.details)

    @property
    def field_names(self) -> frozenset[str]:
        return frozenset(name for placement in self.placements for name in placement.field_names)

    def values(self, profile: Profile) -> FormValues:
        values = FormValues()
        for placement in self.placements:
            placement.fill(profile, values)
        return values


def _texts(places: Mapping[str, str]) -> tuple[Text, ...]:
    return tuple(Text(detail, field_name) for detail, field_name in places.items())


def _helper(role: str, places: Mapping[str, str]) -> tuple[Text, ...]:
    """The interpreter's or preparer's details, e.g. _helper("preparer", {"phone": ...}) for preparer_phone."""
    return _texts({f"{role}_{detail}": field_name for detail, field_name in places.items()})


def _interpreter(*placements: Placement) -> Only:
    return Only("form_reader", (FormReader.INTERPRETER,), placements)


def _preparer(*placements: Placement) -> Only:
    return Only("prepared_by", (FormPreparer.PREPARER,), placements)


_ADDRESS = ("street", "city", "state", "zip_code")


def _physical_address(fields: tuple[str, str, str, str], mailing_too: bool = False) -> tuple[Only, ...]:
    """The physical address (street, city, state, ZIP code) when it isn't the mailing address; with ``mailing_too``,
    the form asks for it either way, so the mailing address goes there when they're the same."""
    physical = Only("mailing_is_physical", (YesNo.NO,),
                    tuple(Text(f"physical_{detail}", name) for detail, name in zip(_ADDRESS, fields)))
    if not mailing_too:
        return (physical,)
    return physical, Only("mailing_is_physical", (YesNo.YES,),
                          tuple(Text(detail, name) for detail, name in zip(_ADDRESS, fields)))


def _other_names(family: str, given: str, middle: str) -> tuple[Only, ...]:
    """One other name used, or "N/A" when there is none (the instructions ask for "N/A", not an empty item)."""
    return (Only("used_other_names", (YesNo.YES,), _texts({
                "other_family_name": family, "other_given_name": given, "other_middle_name": middle})),
            Only("used_other_names", (YesNo.NO,), (Fixed(family, "N/A"),)))


I130 = FormLayout(FormId("I-130"), "Petition for Alien Relative", (
    *_texts({
        "family_name": "#subform[0].Pt2Line4a_FamilyName[0]",
        "given_name": "#subform[0].Pt2Line4b_GivenName[0]",
        "middle_name": "#subform[0].Pt2Line4c_MiddleName[0]",
        "a_number": "#subform[0].#area[4].Pt2Line1_AlienNumber[0]",
        "uscis_account_number": "#subform[0].#area[5].Pt2Line2_USCISOnlineActNumber[0]",
        "ssn": "#subform[0].Pt2Line11_SSN[0]",
        "city_of_birth": "#subform[1].Pt2Line6_CityTownOfBirth[0]",
        "country_of_birth": "#subform[1].Pt2Line7_CountryofBirth[0]",
        "date_of_birth": "#subform[1].Pt2Line8_DateofBirth[0]",
        "street": "#subform[1].Pt2Line10_StreetNumberName[0]",
        "city": "#subform[1].Pt2Line10_CityOrTown[0]",
        "state": "#subform[1].Pt2Line10_State[0]",
        "zip_code": "#subform[1].Pt2Line10_ZipCode[0]",
        "daytime_phone": "#subform[8].Pt6Line3_DaytimePhoneNumber[0]",
        "mobile_phone": "#subform[8].Pt6Line4_MobileNumber[0]",
        "email": "#subform[8].Pt6Line5_Email[0]",
    }),
    Boxes("sex", {Sex.MALE: "#subform[1].Pt2Line9_Male[0]", Sex.FEMALE: "#subform[1].Pt2Line9_Female[0]"}),
    *_other_names("#subform[1].Pt2Line5a_FamilyName[0]", "#subform[1].Pt2Line5b_GivenName[0]",
                  "#subform[1].Pt2Line5c_MiddleName[0]"),
    Boxes("mailing_is_physical", {YesNo.YES: "#subform[1].Pt2Line11_Yes[0]", YesNo.NO: "#subform[1].Pt2Line11_No[0]"}),
    *_physical_address(("#subform[1].Pt2Line12_StreetNumberName[0]", "#subform[1].Pt2Line12_CityOrTown[0]",
                        "#subform[1].Pt2Line12_State[0]", "#subform[1].Pt2Line12_ZipCode[0]"), mailing_too=True),
    Boxes("marital_status", {
        MaritalStatus.SINGLE: "#subform[1].Pt2Line17_Single[0]",
        MaritalStatus.MARRIED: "#subform[1].Pt2Line17_Married[0]",
        MaritalStatus.DIVORCED: "#subform[1].Pt2Line17_Divorced[0]",
        MaritalStatus.WIDOWED: "#subform[1].Pt2Line17_Widowed[0]",
        MaritalStatus.SEPARATED: "#subform[1].Pt2Line17_Separated[0]",
        MaritalStatus.ANNULLED: "#subform[1].Pt2Line17_Annulled[0]",
    }),
    Boxes("filing_for", {
        Relative.SPOUSE: "#subform[0].Pt1Line1_Spouse[0]",
        Relative.PARENT: "#subform[0].Pt1Line1_Parent[0]",
        Relative.SIBLING: "#subform[0].Pt1Line1_Siblings[0]",
        Relative.CHILD: "#subform[0].Pt1Line1_Child[0]",
    }),
    Boxes("petitioner_status", {
        PetitionerStatus.US_CITIZEN: "#subform[2].Pt2Line36_USCitizen[0]",
        PetitionerStatus.PERMANENT_RESIDENT: "#subform[2].Pt2Line36_LPR[0]",
    }),
    # Part 6, the petitioner's statement; Part 7, the interpreter; Part 8, the preparer
    Boxes("form_reader", {
        FormReader.MYSELF: "#subform[8].Pt6Line1Checkbox[0]",
        FormReader.INTERPRETER: "#subform[8].Pt6Line1Checkbox[1]",
    }),
    _interpreter(
        Text("interpreter_language", "#subform[8].Pt6Line1b_Language[0]"),
        Text("interpreter_language", "#subform[9].Pt7_NameofLanguage[0]"),
        *_helper("interpreter", {
            "family_name": "#subform[9].Pt7Line1a_InterpreterFamilyName[0]",
            "given_name": "#subform[9].Pt7Line1b_InterpreterGivenName[0]",
            "business": "#subform[9].Pt7Line2_InterpreterBusinessorOrg[0]",
            "street": "#subform[9].Pt7Line3_StreetNumberName[0]",
            "city": "#subform[9].Pt7Line3_CityOrTown[0]",
            "state": "#subform[9].Pt7Line3_State[0]",
            "zip_code": "#subform[9].Pt7Line3_ZipCode[0]",
            "phone": "#subform[9].Pt7Line4_InterpreterDaytimeTelephone[0]",
            "email": "#subform[9].Pt7Line5_Email[0]",
        }),
    ),
    Boxes("prepared_by", {FormPreparer.PREPARER: "#subform[8].Pt6Line2_Checkbox[0]"}),
    _preparer(
        Joined(("preparer_given_name", "preparer_family_name"), "#subform[8].Pt6Line2_RepresentativeName[0]", " "),
        *_helper("preparer", {
            "family_name": "#subform[9].Pt8Line1a_PreparerFamilyName[0]",
            "given_name": "#subform[9].Pt8Line1b_PreparerGivenName[0]",
            "business": "#subform[9].Pt8Line2_BusinessName[0]",
            "street": "#subform[9].Pt8Line3_StreetNumberName[0]",
            "city": "#subform[9].Pt8Line3_CityOrTown[0]",
            "state": "#subform[9].Pt8Line3_State[0]",
            "zip_code": "#subform[9].Pt8Line3_ZipCode[0]",
            "phone": "#subform[10].Pt8Line4_DaytimePhoneNumber[0]",
            "email": "#subform[10].Pt8Line6_Email[0]",
        }),
    ),
), note="Form I-130 is filed by the U.S. citizen or permanent resident for their relative. Your details go in "
        "Part 2 (the petitioner); the relative's details go in Part 4.")

I131 = FormLayout(FormId("I-131"), "Application for Travel Documents", (
    *_texts({
        "family_name": "P4[0].Part2_Line1_FamilyName[0]",
        "given_name": "P4[0].Part2_Line1_GivenName[0]",
        "middle_name": "P4[0].Part2_Line1_MiddleName[0]",
        "street": "P5[0].Part2_Line3_StreetNumberName[0]",
        "city": "P5[0].Part2_Line3_CityTown[0]",
        "state": "P5[0].Part2_Line3_State[0]",
        "zip_code": "P5[0].Part2_Line3_ZipCode[0]",
        "a_number": "P5[0].#area[0].Part2_Line5_AlienNumber[0]",
        "country_of_birth": "P5[0].Part2_Line6_CountryOfBirth[0]",
        "country_of_citizenship": "P5[0].Part2_Line7_CountryOfCitizenshiporNationality[0]",
        "date_of_birth": "P5[0].Part2_Line9_DateOfBirth[0]",
        "ssn": "P5[0].#area[1].Part2_Line10_SSN[0]",
        "uscis_account_number": "P5[0].Part2_Line11_USCISOnlineAcctNumber[0]",
        "status_at_last_arrival": "P5[0].Part2_Line12_ClassofAdmission[0]",
        "i94_number": "P5[0].Part2_Line13_I94RecordNo[0]",
        "daytime_phone": "#subform[10].Part10_Line1_DayPhone[0]",
        "mobile_phone": "#subform[10].Part10_Line2_MobilePhone[0]",
        "email": "#subform[10].Part10_Line3_Email[0]",
    }),
    Boxes("sex", {Sex.FEMALE: "P5[0].Part2_Line8_Gender[0]", Sex.MALE: "P5[0].Part2_Line8_Gender[1]"}),
    *_other_names("P5[0].Part2_Line2_FamilyName1[0]", "P5[0].Part2_Line2_GivenName1[0]",
                  "P5[0].Part2_Line2_MiddleName1[0]"),
    *_physical_address(("P5[0].Part2_Line4_StreetNumberName[0]", "P5[0].Part2_Line4_CityTown[0]",
                        "P5[0].Part2_Line4_State[0]", "P5[0].Part2_Line4_ZipCode[0]")),
    # Part 11, the interpreter; Part 12, the preparer (this edition has no boxes for them in the applicant's part)
    _interpreter(
        Text("interpreter_language", "#subform[11].P11_Language[0]"),
        *_helper("interpreter", {
            "family_name": "#subform[11].Part11_Line1_InterpreterFamilyName[0]",
            "given_name": "#subform[11].Part11_Line1_InterpreterGivenName[0]",
            "business": "#subform[11].Part11_Line2_NameofBusinessorOrgName[0]",
            "phone": "#subform[11].Part11_Line3_DayPhone[0]",
            "email": "#subform[11].Part11_Line5_Email[0]",
        }),
    ),
    _preparer(*_helper("preparer", {
        "family_name": "#subform[12].Part12_Line1_FamilyName[0]",
        "given_name": "#subform[12].Part12_Line1_GivenName[0]",
        "business": "#subform[12].Part12_Line2_NameofBusinessorOrgName[0]",
        "phone": "#subform[12].Part12_Line3_DayPhone[0]",
        "email": "#subform[12].Part12_Line5_Email[0]",
    })),
))

I485 = FormLayout(FormId("I-485"), "Application to Register Permanent Residence or Adjust Status", (
    *_texts({
        "family_name": "#subform[0].Pt1Line1_FamilyName[0]",
        "given_name": "#subform[0].Pt1Line1_GivenName[0]",
        "middle_name": "#subform[0].Pt1Line1_MiddleName[0]",
        "date_of_birth": "#subform[0].Pt1Line3_DOB[0]",
        "a_number": "#subform[1].Pt1Line4_AlienNumber[2]",
        "city_of_birth": "#subform[1].Pt1Line7_CityTownOfBirth[0]",
        "country_of_birth": "#subform[1].Pt1Line7_CountryOfBirth[0]",
        "country_of_citizenship": "#subform[1].Pt1Line8_CountryofCitizenshipNationality[0]",
        "uscis_account_number": "#subform[1].Pt1Line9_USCISAccountNumber[0]",
        "passport_number": "#subform[1].Pt1Line10_PassportNum[0]",
        "passport_expiration": "#subform[1].Pt1Line10_ExpDate[0]",
        "passport_country": "#subform[1].Pt1Line10_Passport[0]",
        "last_arrival_city": "#subform[1].Pt1Line10_CityTown[0]",
        "last_arrival_state": "#subform[1].Pt1Line10_State[0]",
        "last_arrival_date": "#subform[1].Pt1Line10_DateofArrival[0]",
        "i94_number": "#subform[2].P1Line12_I94[0]",
        "status_at_last_arrival": "#subform[2].Pt1Line12_Status[0]",
        "current_status": "#subform[2].Pt1Line14_Status[0]",
        "ssn": "#subform[3].Pt1Line19_SSN[0]",
        "daytime_phone": "#subform[22].Pt3Line3_DaytimePhoneNumber1[0]",
        "mobile_phone": "#subform[22].Pt3Line4_MobileNumber1[0]",
        "email": "#subform[22].Pt3Line5_Email[0]",
    }),
    Text("a_number", "#subform[0].Pt1Line4_AlienNumber[0]"),  # also in the box at the top of page 1
    *_other_names("#subform[0].Pt1Line2_FamilyName[0]", "#subform[0].Pt1Line2_GivenName[0]",
                  "#subform[0].Pt1Line2_MiddleName[0]"),
    # Item 18 asks for the physical address, then whether it's also the mailing address ("No": the mailing address)
    Boxes("mailing_is_physical", {YesNo.YES: "#subform[2].Pt1Line18_YN[0]", YesNo.NO: "#subform[2].Pt1Line18_YN[1]"}),
    *_physical_address(("#subform[2].Pt1Line18_StreetNumberName[0]", "#subform[2].Pt1Line18_CityOrTown[0]",
                        "#subform[2].Pt1Line18_State[0]", "#subform[2].Pt1Line18_ZipCode[0]"), mailing_too=True),
    Only("mailing_is_physical", (YesNo.NO, None), _texts({
        "street": "#subform[2].Pt1Line18_CurrentStreetNumberName[0]",
        "city": "#subform[2].Pt1Line18_CurrentCityOrTown[0]",
        "state": "#subform[2].Pt1Line18_CurrentState[0]",
        "zip_code": "#subform[2].Pt1Line18_CurrentZipCode[0]",
    })),
    Boxes("sex", {Sex.FEMALE: "#subform[1].Pt1Line6_CB_Sex[0]", Sex.MALE: "#subform[1].Pt1Line6_CB_Sex[1]"}),
    Boxes("marital_status", {
        MaritalStatus.DIVORCED: "#subform[9].Pt6Line1_MaritalStatus[0]",
        MaritalStatus.SINGLE: "#subform[9].Pt6Line1_MaritalStatus[1]",
        MaritalStatus.WIDOWED: "#subform[9].Pt6Line1_MaritalStatus[2]",
        MaritalStatus.MARRIED: "#subform[9].Pt6Line1_MaritalStatus[3]",
        MaritalStatus.ANNULLED: "#subform[9].Pt6Line1_MaritalStatus[4]",
        MaritalStatus.SEPARATED: "#subform[9].Pt6Line1_MaritalStatus[5]",
    }),
    # Part 11, the interpreter; Part 12, the preparer (this edition has no boxes for them in the applicant's part)
    _interpreter(
        Text("interpreter_language", "#subform[22].Part11_NameofLanguage[0]"),
        *_helper("interpreter", {
            "family_name": "#subform[22].Pt11Line1a_FamilyName[0]",
            "given_name": "#subform[22].Pt11Line1b_GivenName[0]",
            "business": "#subform[22].Pt11Line2_OrgName[0]",
            "phone": "#subform[22].P3_Line4_DaytimeTelePhoneNumber[0]",
            "email": "#subform[22].P3_Line6_Email[0]",
        }),
    ),
    _preparer(*_helper("preparer", {
        "family_name": "#subform[23].Pt12Line1_PreparerFamilyName[0]",
        "given_name": "#subform[23].Pt12Line1a_PreparerGivenName[0]",
        "business": "#subform[23].Pt12Line2_BusinessName[0]",
        "phone": "#subform[23].Pt12Line3_PreparerDaytimePhoneNumber1[0]",
        "email": "#subform[23].Pt12Line5_PreparerEmail[0]",
    })),
))

I765 = FormLayout(FormId("I-765"), "Application for Employment Authorization", (
    *_texts({
        "family_name": i765.FAMILY_NAME,
        "given_name": i765.GIVEN_NAME,
        "middle_name": i765.MIDDLE_NAME,
        "street": i765.MAILING_ADDRESS["street number and name (5.b)"],
        "city": i765.MAILING_ADDRESS["city or town (5.d)"],
        "state": i765.MAILING_ADDRESS["state (5.e)"],
        "zip_code": i765.MAILING_ADDRESS["ZIP code (5.f)"],
        "a_number": i765.A_NUMBER,
        "uscis_account_number": i765.USCIS_ACCOUNT_NUMBER,
        "ssn": i765.SSN,
        "country_of_citizenship": i765.CITIZENSHIP[0],
        "city_of_birth": i765.CITY_OF_BIRTH,
        "state_of_birth": i765.STATE_OF_BIRTH,
        "country_of_birth": i765.COUNTRY_OF_BIRTH,
        "date_of_birth": i765.DATE_OF_BIRTH,
        "i94_number": i765.I94_NUMBER,
        "passport_number": i765.PASSPORT,
        "passport_country": i765.DOCUMENT_COUNTRY,
        "passport_expiration": i765.DOCUMENT_EXPIRES,
        "last_arrival_date": i765.LAST_ARRIVAL_DATE,
        "status_at_last_arrival": i765.STATUS_AT_LAST_ARRIVAL,
        "current_status": i765.CURRENT_STATUS,
        "daytime_phone": i765.DAYTIME_PHONE,
        "mobile_phone": i765.MOBILE_PHONE,
        "email": i765.EMAIL,
    }),
    Joined(("last_arrival_city", "last_arrival_state"), i765.LAST_ARRIVAL_PLACE),
    *_other_names(*i765.OTHER_NAMES[:3]),
    Boxes("mailing_is_physical", {YesNo.YES: i765.SAME_ADDRESS_YES, YesNo.NO: i765.SAME_ADDRESS_NO}),
    *_physical_address(tuple(i765.PHYSICAL_ADDRESS.values())),
    Boxes("filed_i765_before", {YesNo.YES: i765.PREVIOUS_I765[0], YesNo.NO: i765.PREVIOUS_I765[1]}),
    Boxes("sex", {Sex.FEMALE: i765.SEX[0], Sex.MALE: i765.SEX[1]}),
    Boxes("marital_status", {
        MaritalStatus.WIDOWED: i765.MARITAL_STATUS[0],
        MaritalStatus.DIVORCED: i765.MARITAL_STATUS[1],
        MaritalStatus.SINGLE: i765.MARITAL_STATUS[2],
        MaritalStatus.MARRIED: i765.MARITAL_STATUS[3],
    }),
    CategoryBoxes("eligibility_category", i765.CATEGORY),
    Boxes("reason_for_applying", {
        ApplicationReason.INITIAL: i765.REASON[0],
        ApplicationReason.REPLACEMENT: i765.REASON[1],
        ApplicationReason.RENEWAL: i765.REASON[2],
    }),
    # Part 3, the applicant's statement; Part 4, the interpreter; Part 5, the preparer
    Boxes("form_reader", {FormReader.MYSELF: i765.READ_IT_MYSELF, FormReader.INTERPRETER: i765.INTERPRETER_READ_IT}),
    _interpreter(
        Text("interpreter_language", i765.INTERPRETER_LANGUAGE),
        Text("interpreter_language", "Page5[0].Part4_NameofLanguage[0]"),
        *_helper("interpreter", {
            "family_name": i765.INTERPRETER_NAME["interpreter's family name (Part 4, 1.a)"],
            "given_name": i765.INTERPRETER_NAME["interpreter's given name (Part 4, 1.b)"],
            "business": "Page4[0].Pt4Line2_InterpreterBusinessorOrg[0]",
            "street": "Page5[0].Pt5Line3a_StreetNumberName[0]",
            "city": "Page5[0].Pt5Line3c_CityOrTown[0]",
            "state": "Page5[0].Pt5Line3d_State[0]",
            "zip_code": "Page5[0].Pt5Line3e_ZipCode[0]",
            "phone": "Page5[0].Pt4Line4_InterpreterDaytimeTelephone[0]",
            "email": "Page5[0].Pt4Line6_Email[0]",
        }),
    ),
    Boxes("prepared_by", {FormPreparer.PREPARER: i765.USED_PREPARER}),
    _preparer(
        Joined(("preparer_given_name", "preparer_family_name"), i765.PREPARER_NAME, " "),
        *_helper("preparer", {
            "family_name": "Page5[0].Pt5Line1a_PreparerFamilyName[0]",
            "given_name": "Page5[0].Pt5Line1b_PreparerGivenName[0]",
            "business": "Page5[0].Pt5Line2_BusinessName[0]",
            "street": "Page5[0].Pt6Line3a_StreetNumberName[0]",
            "city": "Page5[0].Pt6Line3c_CityOrTown[0]",
            "state": "Page5[0].Pt6Line3d_State[0]",
            "zip_code": "Page5[0].Pt6Line3e_ZipCode[0]",
            "phone": "Page5[0].Pt5Line4_DaytimePhoneNumber1[0]",
            "email": "Page5[0].Pt5Line6_Email[0]",
        }),
    ),
))

LAYOUTS = (I130, I131, I485, I765)
