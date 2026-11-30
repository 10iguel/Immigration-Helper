"""Where each saved detail goes on Form I-765 (edition 08/21/25)."""
from immigration_helper.profiles.models import Profile
from immigration_helper.review import i765_rules as fields


def i765_values(profile: Profile) -> dict[str, str]:
    """The I-765 text fields these details fill in; details that aren't saved are left out."""
    places = {
        fields.FAMILY_NAME: profile.family_name,
        fields.GIVEN_NAME: profile.given_name,
        fields.MIDDLE_NAME: profile.middle_name,
        fields.MAILING_ADDRESS["street number and name (5.b)"]: profile.street,
        fields.MAILING_ADDRESS["city or town (5.d)"]: profile.city,
        fields.MAILING_ADDRESS["state (5.e)"]: profile.state,
        fields.MAILING_ADDRESS["ZIP code (5.f)"]: profile.zip_code,
        fields.A_NUMBER: profile.a_number,
        fields.USCIS_ACCOUNT_NUMBER: profile.uscis_account_number,
        fields.SSN: profile.ssn,
        fields.CITIZENSHIP[0]: profile.country_of_citizenship,
        fields.CITY_OF_BIRTH: profile.city_of_birth,
        fields.STATE_OF_BIRTH: profile.state_of_birth,
        fields.COUNTRY_OF_BIRTH: profile.country_of_birth,
        fields.DATE_OF_BIRTH: f"{profile.date_of_birth:%m/%d/%Y}" if profile.date_of_birth else None,
        fields.DAYTIME_PHONE: profile.daytime_phone,
        fields.MOBILE_PHONE: profile.mobile_phone,
        fields.EMAIL: profile.email,
    }
    return {name: str(value) for name, value in places.items() if value is not None}
