"""Saved details ("My details") and filling a blank Form I-765 with them. Every value here is FAKE."""
import pytest

from immigration_helper.accounts import EmailAddress, User
from immigration_helper.profiles import Profile, ProfileNotFoundError, ProfileService
from immigration_helper.review import i765_rules as fields
from immigration_helper.review import read_filled_form
from tests.fakes import InMemoryProfileStore
from tests.form_factory import I765_PDF
from tests.test_api import CREDENTIALS, review_reviewer, signed_up_client

FAKE_DETAILS = {
    "family_name": " Testperson ", "given_name": "Alex", "middle_name": "",
    "a_number": "A-012-345-678", "uscis_account_number": "0000 1111 2222", "ssn": "123-45-6789",
    "date_of_birth": "1990-05-14", "city_of_birth": "Lima", "state_of_birth": "Lima", "country_of_birth": "Peru",
    "country_of_citizenship": "Peru", "daytime_phone": "(801) 555-0100", "mobile_phone": "801.555.0199",
    "email": "Alex@Example.com", "street": "100 Example St", "city": "Provo", "state": "ut",
    "zip_code": "84601",
}
ANA = User(1, EmailAddress("ana@example.com"))


def test_details_are_cleaned_into_one_format():
    text = Profile.parse(FAKE_DETAILS).as_text()

    assert text == {**FAKE_DETAILS, "family_name": "Testperson", "middle_name": None, "a_number": "012345678",
                    "uscis_account_number": "000011112222", "ssn": "123456789", "daytime_phone": "8015550100",
                    "mobile_phone": "8015550199", "email": "alex@example.com", "state": "UT"}
    assert Profile.parse(text).as_text() == text  # what's stored reads back the same


@pytest.mark.parametrize("name, value, message", [
    ("a_number", "12345", "A-Number should be 9 digits"),
    ("ssn", "123-45-678X", "Social Security number should be 9 digits"),
    ("daytime_phone", "555-0100", "daytime phone number should be 10 digits"),
    ("mobile_phone", "555-0199", "mobile phone number should be 10 digits"),
    ("email", "alex.example.com", "valid email address"),
    ("zip_code", "8460", "ZIP code should be 5 digits"),
    ("state", "Utah", "U.S. state or territory"),
    ("date_of_birth", "1990-02-30", "isn't a real date"),
    ("date_of_birth", "2999-01-01", "should be in the past"),
    ("city", "x" * 101, "100 characters or fewer"),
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


def test_a_blank_i765_is_filled_in_with_the_saved_details():
    service = ProfileService(InMemoryProfileStore(), I765_PDF.read_bytes())
    service.save(ANA, Profile.parse(FAKE_DETAILS))

    form = read_filled_form(service.filled_i765(ANA))

    assert [form.text(name) for name in (fields.FAMILY_NAME, fields.A_NUMBER, fields.SSN, fields.DATE_OF_BIRTH,
                                          fields.COUNTRY_OF_BIRTH, fields.MAILING_ADDRESS["state (5.e)"],
                                          fields.CITIZENSHIP[0], fields.STATE_OF_BIRTH, fields.MOBILE_PHONE,
                                          fields.EMAIL)] == [
        "Testperson", "012345678", "123456789", "05/14/1990", "Peru", "UT", "Peru", "Lima", "8015550199",
        "alex@example.com"]
    checked = {issue.location for issue in review_reviewer().review(form)}
    assert {"Part 2, Item Numbers 1.a. - 1.b.", "Part 2, Item Numbers 5.a. - 5.f.", "Part 2, Item Number 8",
            "Part 2, Item Numbers 14.a. - 14.b.", "Part 2, Item Numbers 15.a. - 15.c.", "Part 2, Item Number 16",
            "Part 3, Item Number 3", "Part 3, Item Numbers 4. - 5."}.isdisjoint(checked)  # filled parts pass the review


def test_saving_an_empty_profile_deletes_it_and_filling_needs_saved_details():
    store = InMemoryProfileStore()
    service = ProfileService(store, I765_PDF.read_bytes())
    service.save(ANA, Profile(given_name="Alex"))

    service.save(ANA, Profile())

    assert store.profiles == {}
    with pytest.raises(ProfileNotFoundError):
        service.filled_i765(ANA)
    with pytest.raises(ValueError, match="another form"):
        ProfileService(store, (I765_PDF.parent / "i-130.pdf").read_bytes())


def test_profile_api_saves_shows_fills_and_deletes_the_details():
    client = signed_up_client()
    assert set(client.get("/api/profile").json().values()) == {None}

    saved = client.put("/api/profile", json=FAKE_DETAILS)
    pdf = client.get("/api/profile/i-765.pdf")

    assert saved.status_code == 200 and saved.headers["cache-control"] == "no-store"
    assert client.get("/api/profile").json() == saved.json()
    assert saved.json()["ssn"] == "123456789"
    assert (pdf.headers["content-type"], pdf.headers["cache-control"]) == ("application/pdf", "no-store")
    assert "attachment" in pdf.headers["content-disposition"]
    assert read_filled_form(pdf.content).text(fields.GIVEN_NAME) == "Alex"
    assert client.delete("/api/profile").status_code == 204
    assert client.get("/api/profile/i-765.pdf").status_code == 404
    assert client.delete("/api/profile").status_code == 404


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
    assert client.get("/api/profile/i-765.pdf").status_code == 401
    client.post("/api/auth/signup", json={"email": "bo@example.com", "password": "another password"})
    assert set(client.get("/api/profile").json().values()) == {None}
    assert client.get("/api/profile/i-765.pdf").status_code == 404
    client.post("/api/auth/login", json=CREDENTIALS)
    assert client.get("/api/profile").json()["family_name"] == "Testperson"
