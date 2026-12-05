"""Saved details ("My details") and filling blank official forms with them. Every value here is FAKE."""
from dataclasses import fields as dataclass_fields

import pytest

from immigration_helper.accounts import EmailAddress, User
from immigration_helper.models import FormId
from immigration_helper.profiles import FormNotFillableError, Profile, ProfileNotFoundError, ProfileService
from immigration_helper.profiles.form_layouts import LAYOUTS, I765, FormLayout, Text
from immigration_helper.review import FilledForm, Severity, read_filled_form
from immigration_helper.review import i765_rules as fields
from tests.fakes import InMemoryProfileStore
from tests.form_factory import I765_PDF, blank_forms
from tests.test_api import CREDENTIALS, review_reviewer, signed_up_client

FAKE_DETAILS = {
    "family_name": " Testperson ", "given_name": "Alex", "middle_name": "",
    "a_number": "A-012-345-678", "uscis_account_number": "0000 1111 2222", "ssn": "123-45-6789",
    "date_of_birth": "1990-05-14", "city_of_birth": "Lima", "state_of_birth": "Lima", "country_of_birth": "Peru",
    "country_of_citizenship": "Peru", "daytime_phone": "(801) 555-0100", "mobile_phone": "801.555.0199",
    "email": "Alex@Example.com", "street": "100 Example St", "city": "Provo", "state": "ut",
    "zip_code": "84601", "mailing_is_physical": "no", "physical_street": "400 Example Rd", "physical_city": "Orem",
    "physical_state": "UT", "physical_zip_code": "84058", "used_other_names": "yes", "other_family_name": "Oldname",
    "other_given_name": "Alex", "other_middle_name": "", "filed_i765_before": "no", "sex": "Female",
    "marital_status": "single", "i94_number": "123456789 a1",
    "passport_number": "X0000000", "passport_country": "Peru", "passport_expiration": "2030-01-31",
    "last_arrival_date": "2024-01-02", "last_arrival_city": "Miami", "last_arrival_state": "fl",
    "status_at_last_arrival": "B-2 visitor", "current_status": "B-2 visitor", "eligibility_category": "c 9",
    "filing_for": "spouse", "petitioner_status": "permanent_resident", "reason_for_applying": "renewal",
    "form_reader": "interpreter", "interpreter_language": "Spanish", "prepared_by": "preparer",
    "interpreter_family_name": "Helper", "interpreter_given_name": "Ines",
    "interpreter_business": "Example Language Co",
    "interpreter_street": "200 Example Ave", "interpreter_city": "Orem", "interpreter_state": "UT",
    "interpreter_zip_code": "84057", "interpreter_phone": "(801) 555-0111", "interpreter_email": "ines@example.com",
    "preparer_family_name": "Preparer", "preparer_given_name": "Pat", "preparer_business": "Example Legal Aid",
    "preparer_street": "300 Example Blvd", "preparer_city": "Provo", "preparer_state": "UT",
    "preparer_zip_code": "84604", "preparer_phone": "8015550122", "preparer_email": "pat@example.com",
}
ANA = User(1, EmailAddress("ana@example.com"))


def filled(form: str, details: dict[str, str] = FAKE_DETAILS) -> FilledForm:
    service = ProfileService(InMemoryProfileStore(), blank_forms())
    service.save(ANA, Profile.parse(details))
    return read_filled_form(service.filled_form(ANA, FormId(form)))


def test_details_are_cleaned_into_one_format():
    text = Profile.parse(FAKE_DETAILS).as_text()

    assert text == {**FAKE_DETAILS, "family_name": "Testperson", "middle_name": None, "a_number": "012345678",
                    "uscis_account_number": "000011112222", "ssn": "123456789", "daytime_phone": "8015550100",
                    "mobile_phone": "8015550199", "email": "alex@example.com", "state": "UT", "sex": "female",
                    "i94_number": "123456789A1", "last_arrival_state": "FL", "eligibility_category": "(c)(9)",
                    "interpreter_phone": "8015550111", "other_middle_name": None}
    assert Profile.parse(text).as_text() == text  # what's stored reads back the same


@pytest.mark.parametrize("name, value, message", [
    ("a_number", "12345", "A-Number should be 9 digits"),
    ("ssn", "123-45-678X", "Social Security number should be 9 digits"),
    ("daytime_phone", "555-0100", "daytime phone number should be 10 digits"),
    ("mobile_phone", "555-0199", "mobile phone number should be 10 digits"),
    ("email", "alex.example.com", "valid email address"),
    ("zip_code", "8460", "ZIP code should be 5 digits"),
    ("state", "Utah", "U.S. state or territory"),
    ("date_of_birth", "1990-02-30", "date of birth isn't a real date"),
    ("date_of_birth", "2999-01-01", "should be in the past"),
    ("last_arrival_date", "2999-01-01", "date of your last arrival should be in the past"),
    ("passport_expiration", "2030-13-01", "passport expiration date isn't a real date"),
    ("city", "x" * 101, "100 characters or fewer"),
    ("sex", "unknown", "sex should be one of: female, male"),
    ("marital_status", "engaged", "marital status should be one of"),
    ("i94_number", "9876", "I-94 number should be 11 characters"),
    ("eligibility_category", "(b)(9)", "should look like"),
    ("reason_for_applying", "first time", "reason for applying should be one of: initial, replacement, renewal"),
    ("interpreter_zip_code", "8405", "The interpreter's ZIP code should be 5 digits"),
    ("preparer_phone", "555-0122", "The preparer's daytime phone number should be 10 digits"),
    ("physical_zip_code", "8405", "The physical address's ZIP code should be 5 digits"),
    ("filed_i765_before", "maybe", "filed Form I-765 before should be one of: yes, no"),
])
def test_wrong_details_are_rejected_without_repeating_the_value(name, value, message):
    with pytest.raises(ValueError, match=message) as error:
        Profile.parse({name: value})
    assert value not in str(error.value)


def test_unknown_details_and_empty_profiles():
    with pytest.raises(ValueError, match="Unknown details: passport"):
        Profile.parse({"passport": "X1"})
    assert Profile.parse({"family_name": "  ", "ssn": None}).is_empty()
    assert "123456789" not in repr(Profile.parse(FAKE_DETAILS))  # values can't leak into logs through repr


def test_every_detail_is_used_by_a_form_and_the_most_repeated_ones_by_all():
    used = set().union(*(layout.details for layout in LAYOUTS))
    in_every_form = set.intersection(*(set(layout.details) for layout in LAYOUTS))

    assert used == {field.name for field in dataclass_fields(Profile)}
    assert {"family_name", "a_number", "ssn", "date_of_birth", "country_of_birth", "sex", "street",
            "daytime_phone", "email"} <= in_every_form
    assert "eligibility_category" not in in_every_form


def test_a_blank_i765_is_filled_in_with_the_saved_details():
    form = filled("I-765")

    assert [form.text(name) for name in (fields.FAMILY_NAME, fields.A_NUMBER, fields.SSN, fields.DATE_OF_BIRTH,
                                          fields.COUNTRY_OF_BIRTH, fields.MAILING_ADDRESS["state (5.e)"],
                                          fields.CITIZENSHIP[0], fields.STATE_OF_BIRTH, fields.MOBILE_PHONE,
                                          fields.EMAIL, fields.I94_NUMBER, fields.LAST_ARRIVAL_PLACE,
                                          fields.LAST_ARRIVAL_DATE, *fields.CATEGORY)] == [
        "Testperson", "012345678", "123456789", "05/14/1990", "Peru", "UT", "Peru", "Lima", "8015550199",
        "alex@example.com", "123456789A1", "Miami, FL", "01/02/2024", "c", "9", ""]
    assert form.selected(fields.SEX) == [fields.SEX[0]]
    assert form.selected(fields.MARITAL_STATUS) == [fields.MARITAL_STATUS[2]]  # single
    checked = {issue.location for issue in review_reviewer().review(form)}
    assert {"Part 2, Item Numbers 1.a. - 1.b.", "Part 2, Item Numbers 5.a. - 5.f.", "Part 2, Item Number 8",
            "Part 2, Item Number 10", "Part 2, Item Number 11", "Part 2, Item Numbers 14.a. - 14.b.",
            "Part 2, Item Numbers 15.a. - 15.c.", "Part 2, Item Number 16", "Part 3, Item Number 3",
            "Part 3, Item Numbers 4. - 5."}.isdisjoint(checked)  # filled parts pass the review


def test_i765_gets_the_reason_the_statement_and_who_helped():
    form = filled("I-765")

    assert form.selected(fields.REASON) == [fields.REASON[2]]  # renewal
    assert form.selected((fields.READ_IT_MYSELF, fields.INTERPRETER_READ_IT, fields.USED_PREPARER)) == [
        fields.INTERPRETER_READ_IT, fields.USED_PREPARER]
    interpreter_language = "Page5[0].Part4_NameofLanguage[0]"
    interpreter_phone = "Page5[0].Pt4Line4_InterpreterDaytimeTelephone[0]"
    assert [form.text(name) for name in (fields.INTERPRETER_LANGUAGE, interpreter_language,
                                          *fields.INTERPRETER_NAME.values(), interpreter_phone,
                                          fields.PREPARER_NAME, "Page5[0].Pt6Line3e_ZipCode[0]")] == [
        "Spanish", "Spanish", "Helper", "Ines", "8015550111", "Pat Preparer", "84604"]
    checked = {issue.location for issue in review_reviewer().review(form)}
    assert {"Part 1, Item Number 1", "Part 3, Item Numbers 1.a. - 2."}.isdisjoint(checked)


def test_i765_gets_the_physical_address_other_names_and_earlier_filings():
    form = filled("I-765")

    assert form.selected((fields.SAME_ADDRESS_YES, fields.SAME_ADDRESS_NO, *fields.PREVIOUS_I765)) == [
        fields.SAME_ADDRESS_NO, fields.PREVIOUS_I765[1]]
    assert [form.text(name) for name in (*fields.PHYSICAL_ADDRESS.values(), *fields.OTHER_NAMES[:3])] == [
        "400 Example Rd", "Orem", "UT", "84058", "Oldname", "Alex", ""]
    checked = {issue.location for issue in review_reviewer().review(form)}
    assert {"Part 2, Item Numbers 2.a. - 4.c.", "Part 2, Item Number 6", "Part 2, Item Numbers 7.a. - 7.e.",
            "Part 2, Item Number 12"}.isdisjoint(checked)


@pytest.mark.parametrize("form, other_family_name", [
    ("I-130", "#subform[1].Pt2Line5a_FamilyName[0]"), ("I-131", "P5[0].Part2_Line2_FamilyName1[0]"),
    ("I-485", "#subform[0].Pt1Line2_FamilyName[0]"), ("I-765", fields.OTHER_NAMES[0]),
])
def test_no_other_names_is_written_as_not_applicable(form, other_family_name):
    assert filled(form, {**FAKE_DETAILS, "used_other_names": "no"}).text(other_family_name) == "N/A"


def test_a_physical_address_that_is_the_mailing_address_goes_where_the_form_asks_for_it():
    same = {**FAKE_DETAILS, "mailing_is_physical": "yes"}
    i485, i130, i765 = filled("I-485", same), filled("I-130", same), filled("I-765", same)

    assert [i485.text("#subform[2].Pt1Line18_StreetNumberName[0]"),
            i485.text("#subform[2].Pt1Line18_CurrentStreetNumberName[0]")] == ["100 Example St", ""]
    assert i485.selected(("#subform[2].Pt1Line18_YN[0]", "#subform[2].Pt1Line18_YN[1]")) == [
        "#subform[2].Pt1Line18_YN[0]"]
    assert i130.text("#subform[1].Pt2Line12_StreetNumberName[0]") == "100 Example St"
    assert i765.text(fields.PHYSICAL_ADDRESS["street number and name (7.a)"]) == ""  # only asked for if different
    different = filled("I-485")
    assert [different.text("#subform[2].Pt1Line18_StreetNumberName[0]"),
            different.text("#subform[2].Pt1Line18_CurrentStreetNumberName[0]")] == ["400 Example Rd", "100 Example St"]


def test_helpers_details_are_left_off_when_nobody_helped():
    form = filled("I-765", {**FAKE_DETAILS, "form_reader": "myself", "prepared_by": "myself"})

    assert form.selected((fields.READ_IT_MYSELF, fields.INTERPRETER_READ_IT, fields.USED_PREPARER)) == [
        fields.READ_IT_MYSELF]
    preparer_family_name = "Page5[0].Pt5Line1a_PreparerFamilyName[0]"
    assert [form.text(name) for name in (fields.INTERPRETER_LANGUAGE, *fields.INTERPRETER_NAME.values(),
                                          fields.PREPARER_NAME, preparer_family_name)] == [""] * 5


@pytest.mark.parametrize("form, family_name, a_number, date_of_birth, female", [
    ("I-130", "#subform[0].Pt2Line4a_FamilyName[0]", "#subform[0].#area[4].Pt2Line1_AlienNumber[0]",
     "#subform[1].Pt2Line8_DateofBirth[0]", "#subform[1].Pt2Line9_Female[0]"),
    ("I-131", "P4[0].Part2_Line1_FamilyName[0]", "P5[0].#area[0].Part2_Line5_AlienNumber[0]",
     "P5[0].Part2_Line9_DateOfBirth[0]", "P5[0].Part2_Line8_Gender[0]"),
    ("I-485", "#subform[0].Pt1Line1_FamilyName[0]", "#subform[1].Pt1Line4_AlienNumber[2]",
     "#subform[0].Pt1Line3_DOB[0]", "#subform[1].Pt1Line6_CB_Sex[0]"),
])
def test_the_other_forms_are_filled_in_and_pass_the_format_checks(form, family_name, a_number, date_of_birth, female):
    filled_form = filled(form)

    assert [filled_form.text(name) for name in (family_name, a_number, date_of_birth)] == [
        "Testperson", "012345678", "05/14/1990"]
    assert filled_form.selected((female,)) == [female]
    assert [issue for issue in review_reviewer().review(filled_form) if issue.severity is Severity.ERROR] == []


def test_read_only_copies_are_filled_too():
    form = filled("I-485")
    a_number_copies = [name for name in form.values if name.endswith("Pt1Line4_AlienNumber[24]")]

    assert [form.text(name) for name in a_number_copies] == ["012345678"]  # the A-Number on the last page
    assert form.text("#subform[24].Pt1Line1_FamilyName[1]") == "Testperson"


def test_form_i130_gets_its_own_questions():
    form = filled("I-130")

    assert form.selected(("#subform[0].Pt1Line1_Spouse[0]", "#subform[0].Pt1Line1_Child[0]",
                          "#subform[2].Pt2Line36_USCitizen[0]", "#subform[2].Pt2Line36_LPR[0]")) == [
        "#subform[0].Pt1Line1_Spouse[0]", "#subform[2].Pt2Line36_LPR[0]"]
    language, preparer_name = "#subform[8].Pt6Line1b_Language[0]", "#subform[8].Pt6Line2_RepresentativeName[0]"
    assert [form.text(name) for name in (language, preparer_name, "#subform[10].Pt8Line4_DaytimePhoneNumber[0]")] == [
        "Spanish", "Pat Preparer", "8015550122"]


def test_saving_an_empty_profile_deletes_it_and_filling_needs_saved_details():
    store = InMemoryProfileStore()
    service = ProfileService(store, blank_forms())
    service.save(ANA, Profile(given_name="Alex"))

    service.save(ANA, Profile())

    assert store.profiles == {}
    with pytest.raises(ProfileNotFoundError):
        service.filled_form(ANA, I765.form)
    with pytest.raises(FormNotFillableError):
        service.filled_form(ANA, FormId("I-864"))


def test_every_form_needs_its_blank_pdf_with_every_field_in_it():
    with pytest.raises(ValueError, match="No blank Form I-130"):
        ProfileService(InMemoryProfileStore(), [I765_PDF.read_bytes()])
    renamed = FormLayout(I765.form, I765.title, (Text("ssn", "Page2[0].Line12b_SocialSecurity[0]"),))
    with pytest.raises(ValueError, match="no fields named Page2"):
        ProfileService(InMemoryProfileStore(), blank_forms(), [renamed])


def test_profile_api_saves_shows_fills_and_deletes_the_details():
    client = signed_up_client()
    assert set(client.get("/api/profile").json().values()) == {None}

    saved = client.put("/api/profile", json=FAKE_DETAILS)
    pdf = client.get("/api/profile/i-765.pdf")

    assert saved.status_code == 200 and saved.headers["cache-control"] == "no-store"
    assert client.get("/api/profile").json() == saved.json()
    assert saved.json()["ssn"] == "123456789"
    assert (pdf.headers["content-type"], pdf.headers["cache-control"]) == ("application/pdf", "no-store")
    assert 'filename="I-765-with-my-details.pdf"' in pdf.headers["content-disposition"]
    assert read_filled_form(pdf.content).text(fields.GIVEN_NAME) == "Alex"
    assert read_filled_form(client.get("/api/profile/i-485.pdf").content).form == FormId("I-485")
    assert client.get("/api/profile/i-864.pdf").status_code == 404
    assert client.get("/api/profile/passport.pdf").status_code == 404
    assert client.delete("/api/profile").status_code == 204
    assert client.get("/api/profile/i-765.pdf").json()["detail"] == "Save your details first."
    assert client.delete("/api/profile").status_code == 404


def test_profile_api_lists_the_forms_and_the_details_each_one_uses():
    forms = signed_up_client().get("/api/profile/forms").json()

    assert [form["form"] for form in forms] == ["I-130", "I-131", "I-485", "I-765"]
    by_form = {form["form"]: form for form in forms}
    assert "eligibility_category" in by_form["I-765"]["details"]
    assert "eligibility_category" not in by_form["I-485"]["details"]
    assert by_form["I-765"]["details"][:3] == ["family_name", "given_name", "middle_name"]  # in ProfileFields order
    assert by_form["I-130"]["note"].startswith("Form I-130 is filed by")


def test_profile_api_rejects_wrong_details_without_saving_them():
    client = signed_up_client()

    wrong = client.put("/api/profile", json={**FAKE_DETAILS, "ssn": "123-45-678X"})

    assert wrong.status_code == 422
    assert wrong.json()["detail"] == "The Social Security number should be 9 digits."
    assert "678X" not in wrong.text
    assert client.put("/api/profile", json={"passport": "X1"}).status_code == 422
    assert set(client.get("/api/profile").json().values()) == {None}


def test_details_need_login_and_belong_to_one_user():
    client = signed_up_client()
    client.put("/api/profile", json=FAKE_DETAILS)
    client.cookies.clear()

    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/profile/forms").status_code == 401
    assert client.get("/api/profile/i-765.pdf").status_code == 401
    client.post("/api/auth/signup", json={"email": "bo@example.com", "password": "another password"})
    assert set(client.get("/api/profile").json().values()) == {None}
    assert client.get("/api/profile/i-765.pdf").status_code == 404
    client.post("/api/auth/login", json=CREDENTIALS)
    assert client.get("/api/profile").json()["family_name"] == "Testperson"
