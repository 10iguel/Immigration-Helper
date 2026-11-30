"""Saving a user's details and using them to fill in a blank form."""
from typing import Protocol

from immigration_helper.accounts import User
from immigration_helper.profiles.i765 import i765_values
from immigration_helper.profiles.models import Profile
from immigration_helper.review import I765, fill_form, read_filled_form


class ProfileNotFoundError(Exception):
    """The user hasn't saved any details yet."""


class ProfileStore(Protocol):
    def load(self, user_id: int) -> Profile | None: ...

    def save(self, user_id: int, profile: Profile) -> None:
        """Replaces the user's saved details."""

    def delete(self, user_id: int) -> bool:
        """True if the user had saved details."""


class ProfileService:
    def __init__(self, store: ProfileStore, blank_i765: bytes):
        if read_filled_form(blank_i765).form != I765:  # fails at startup, not when a user asks for a form
            raise ValueError("The blank form given for Form I-765 is another form.")
        self._store = store
        self._blank_i765 = blank_i765

    def profile(self, user: User) -> Profile:
        """The saved details, or an empty profile when there are none."""
        return self._store.load(user.user_id) or Profile()

    def save(self, user: User, profile: Profile) -> None:
        """Saving an empty profile deletes the saved details."""
        if profile.is_empty():
            self._store.delete(user.user_id)
        else:
            self._store.save(user.user_id, profile)

    def delete(self, user: User) -> None:
        if not self._store.delete(user.user_id):
            raise ProfileNotFoundError()

    def filled_i765(self, user: User) -> bytes:
        """A blank Form I-765 with the user's details filled in, built in memory and never stored."""
        profile = self._store.load(user.user_id)
        if profile is None:
            raise ProfileNotFoundError()
        return fill_form(self._blank_i765, i765_values(profile))
