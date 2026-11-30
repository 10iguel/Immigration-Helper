"""HTTP endpoints for "My details": see, save and delete them, and download a Form I-765 filled in with them."""
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict

from immigration_helper.accounts import User
from immigration_helper.profiles import Profile, ProfileNotFoundError, ProfileService

_NO_STORE = {"Cache-Control": "no-store"}  # personal details: browsers and proxies shouldn't keep a copy


class ProfileFields(BaseModel):
    """The details as text; leave one out or send null when it isn't known. The date of birth is yyyy-mm-dd."""
    model_config = ConfigDict(extra="forbid")

    family_name: str | None = None
    given_name: str | None = None
    middle_name: str | None = None
    a_number: str | None = None
    uscis_account_number: str | None = None
    ssn: str | None = None
    date_of_birth: str | None = None
    city_of_birth: str | None = None
    state_of_birth: str | None = None
    country_of_birth: str | None = None
    country_of_citizenship: str | None = None
    daytime_phone: str | None = None
    mobile_phone: str | None = None
    email: str | None = None
    street: str | None = None
    city: str | None = None
    state: str | None = None
    zip_code: str | None = None


def profile_routes(profiles: ProfileService, current_user: Callable[..., User]) -> APIRouter:
    router = APIRouter(prefix="/api/profile")
    LoggedIn = Annotated[User, Depends(current_user)]

    def details(profile: Profile, response: Response) -> ProfileFields:
        response.headers.update(_NO_STORE)
        return ProfileFields(**profile.as_text())

    @router.get("")
    def get_profile(user: LoggedIn, response: Response) -> ProfileFields:
        return details(profiles.profile(user), response)

    @router.put("")
    def save_profile(request: ProfileFields, user: LoggedIn, response: Response) -> ProfileFields:
        try:
            profile = Profile.parse(request.model_dump())
        except ValueError as error:  # the message names the detail and the problem, never the value
            raise HTTPException(status_code=422, detail=str(error))
        profiles.save(user, profile)
        return details(profile, response)

    @router.delete("", status_code=204)
    def delete_profile(user: LoggedIn) -> Response:
        try:
            profiles.delete(user)
        except ProfileNotFoundError:
            raise HTTPException(status_code=404, detail="You have no saved details.")
        return Response(status_code=204)

    @router.get("/i-765.pdf")
    def filled_i765(user: LoggedIn) -> Response:
        try:
            pdf = profiles.filled_i765(user)
        except ProfileNotFoundError:
            raise HTTPException(status_code=404, detail="Save your details first.")
        return Response(pdf, media_type="application/pdf", headers={
            **_NO_STORE, "Content-Disposition": 'attachment; filename="I-765-with-my-details.pdf"'})

    return router
