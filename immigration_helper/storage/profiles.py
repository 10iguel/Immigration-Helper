"""Users' saved details (user_profile) in PostgreSQL.

The values are stored as plain text for now (fake data only). Encrypting them later changes only this file.
"""
from dataclasses import fields

from psycopg import sql

from immigration_helper.profiles import Profile
from immigration_helper.storage.database import Database

_COLUMNS = [field.name for field in fields(Profile)]  # the columns are named like the Profile fields


class PostgresProfileStore:
    def __init__(self, database: Database):
        self._database = database

    def load(self, user_id: int) -> Profile | None:
        query = sql.SQL("SELECT {} FROM user_profile WHERE user_id = %s").format(
            sql.SQL(", ").join(map(sql.Identifier, _COLUMNS)))
        with self._database.connect() as connection:
            row = connection.execute(query, (user_id,)).fetchone()
        return Profile.parse(row) if row else None

    def save(self, user_id: int, profile: Profile) -> None:
        columns = [sql.Identifier(name) for name in _COLUMNS]
        query = sql.SQL(
            "INSERT INTO user_profile (user_id, {columns}) VALUES (%s, {values}) "
            "ON CONFLICT (user_id) DO UPDATE SET ({columns}, updated_at) = ({excluded}, now())"
        ).format(
            columns=sql.SQL(", ").join(columns),
            values=sql.SQL(", ").join(sql.Placeholder() * len(columns)),
            excluded=sql.SQL(", ").join(sql.SQL("EXCLUDED.{}").format(column) for column in columns),
        )
        text = profile.as_text()
        with self._database.connect() as connection:
            connection.execute(query, (user_id, *(text[name] for name in _COLUMNS)))

    def delete(self, user_id: int) -> bool:
        with self._database.connect() as connection:
            deleted = connection.execute("DELETE FROM user_profile WHERE user_id = %s", (user_id,)).rowcount
        return deleted == 1
