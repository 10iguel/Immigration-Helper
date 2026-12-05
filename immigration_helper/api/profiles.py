"""HTTP endpoints for "My details": see, save and delete them, list the forms they fill in, and download one of those
forms filled in with them."""
from collections.abc import Callable
from dataclasses import fields
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, create_model

from immigration_helper.accounts import User
from immigration_helper.models import FormId
from immigration_helper.profiles import FormNotFillableError, Profile, ProfileNotFoundError, ProfileService

_NO_STORE = {"Cache-Control": "no-store"}  # personal details: browsers and proxies shouldn't keep a copy
_DETAILS = [field.name for field in fields(Profile)]

# Every detail as text; leave one out or send null when it isn't known. Dates are yyyy-mm-dd.
ProfileFields = create_model(
    "ProfileFields", __config__=ConfigDict(extra="forbid"), **{name: (str | None, None) for name in _DETAILS})


class FillableForm(BaseModel):
    form: str  # e.g. "I-765"
    title: str
    details: list[str]  # the details this form uses, in the order of ProfileFields
    note: str | None


def profile_routes(profiles: ProfileService, current_user: Callable[..., User]) -> APIRouter:
    router = APIRouter(prefix="/api/profile")
    LoggedIn = Annotated[User, Depends(current_user)]

    def details(profile: Profile, response: Response) -> BaseModel:
        response.headers.update(_NO_STORE)
        return ProfileFields(**profile.as_text())

    @router.get("", response_model=ProfileFields)
    def get_profile(user: LoggedIn, response: Response) -> BaseModel:
        return details(profiles.profile(user), response)

    @router.put("", response_model=ProfileFields)
    def save_profile(request: ProfileFields, user: LoggedIn, response: Response) -> BaseModel:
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

    @router.get("/forms")
    def fillable_forms(_: LoggedIn) -> list[FillableForm]:
        return [FillableForm(form=str(layout.form), title=layout.title, note=layout.note,
                             details=[name for name in _DETAILS if name in layout.details])
                for layout in profiles.fillable_forms()]

    @router.get("/{form_name}.pdf")
    def filled_form(form_name: str, user: LoggedIn) -> Response:
        """e.g. /api/profile/i-765.pdf"""
        not_fillable = HTTPException(status_code=404, detail="ClearPath can't fill in this form.")
        try:
            form = FormId(form_name.upper())
        except ValueError:
            raise not_fillable
        try:
            pdf = profiles.filled_form(user, form)
        except FormNotFillableError:
            raise not_fillable
        except ProfileNotFoundError:
            raise HTTPException(status_code=404, detail="Save your details first.")
        return Response(pdf, media_type="application/pdf", headers={
            **_NO_STORE, "Content-Disposition": f'attachment; filename="{form}-with-my-details.pdf"'})

    return router
