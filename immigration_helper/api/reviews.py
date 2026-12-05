"""HTTP endpoints for form review: upload a filled-in form, list past reviews, open one, delete one."""
from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from pydantic import BaseModel

from immigration_helper.accounts import User
from immigration_helper.review import (
    MAX_UPLOAD_BYTES,
    Review,
    ReviewNotFoundError,
    ReviewService,
    ReviewSummary,
    UnreadableFormError,
)


class IssueResponse(BaseModel):
    severity: str  # error or warning
    location: str
    message: str
    source: str | None  # the instruction passage behind the check
    fields: list[str]  # the names of the PDF fields at the location, for pointing at them


class ReviewSummaryResponse(BaseModel):
    id: int
    form: str
    filename: str
    checked_at: datetime
    errors: int
    warnings: int

    @classmethod
    def of(cls, summary: ReviewSummary) -> "ReviewSummaryResponse":
        return cls(id=summary.review_id, form=str(summary.form), filename=summary.filename,
                   checked_at=summary.checked_at, errors=summary.errors, warnings=summary.warnings)


class ReviewResponse(ReviewSummaryResponse):
    checks: Literal["every_item", "format"]  # every item of the form, or only the format of what's filled in
    issues: list[IssueResponse]

    @classmethod
    def of_review(cls, review: Review, reviews: ReviewService) -> "ReviewResponse":
        form = review.summary.form
        return cls(**ReviewSummaryResponse.of(review.summary).model_dump(),
                   checks="every_item" if reviews.checks_every_item(form) else "format", issues=[
            IssueResponse(severity=issue.severity.value, location=issue.location, message=issue.message,
                          source=issue.instruction_label, fields=list(reviews.fields_at(form, issue.location)))
            for issue in review.issues
        ])


def review_routes(reviews: ReviewService, current_user: Callable[..., User]) -> APIRouter:
    router = APIRouter(prefix="/api/reviews")
    LoggedIn = Annotated[User, Depends(current_user)]
    not_found = HTTPException(status_code=404, detail="Review not found.")

    def _response(review: Review) -> ReviewResponse:
        return ReviewResponse.of_review(review, reviews)

    @router.post("", status_code=201)
    def check_form(file: UploadFile, user: LoggedIn) -> ReviewResponse:
        try:
            return _response(reviews.check(user, file.filename or "form.pdf", _read(file)))
        except UnreadableFormError as error:  # messages written for the user, with no form values in them
            raise HTTPException(status_code=422, detail=str(error))

    @router.put("/{review_id}")
    def check_again(review_id: int, file: UploadFile, user: LoggedIn) -> ReviewResponse:
        """Checks the corrected form and replaces the review's issues with what's left."""
        try:
            return _response(reviews.recheck(user, review_id, file.filename or "form.pdf", _read(file)))
        except ReviewNotFoundError:
            raise not_found
        except UnreadableFormError as error:
            raise HTTPException(status_code=422, detail=str(error))

    @router.get("")
    def list_reviews(user: LoggedIn) -> list[ReviewSummaryResponse]:
        return [ReviewSummaryResponse.of(summary) for summary in reviews.reviews(user)]

    @router.get("/{review_id}")
    def get_review(review_id: int, user: LoggedIn) -> ReviewResponse:
        try:
            return _response(reviews.review(user, review_id))
        except ReviewNotFoundError:
            raise not_found

    @router.delete("/{review_id}", status_code=204)
    def delete_review(review_id: int, user: LoggedIn) -> Response:
        try:
            reviews.delete(user, review_id)
        except ReviewNotFoundError:
            raise not_found
        return Response(status_code=204)

    return router


def _read(file: UploadFile) -> bytes:
    data = file.file.read(MAX_UPLOAD_BYTES + 1)  # read one byte more than allowed to detect large files
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="The file is too large. Upload a PDF of 5 MB or less.")
    return data
