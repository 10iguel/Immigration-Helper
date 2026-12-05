"""Start the API for the web chat page, from the project root (PostgreSQL must be running: docker compose up -d):

    python -m immigration_helper.api            # http://127.0.0.1:8000, used by the Next.js app in web/
"""
import argparse
import logging

import uvicorn

from immigration_helper import config
from immigration_helper.accounts import AccountService
from immigration_helper.answering.assistant import Assistant
from immigration_helper.api.app import create_app
from immigration_helper.history import ChatService
from immigration_helper.ingestion import ChunkStore
from immigration_helper.profiles import ProfileService
from immigration_helper.review import FormReviewer, OfficialForms, ReviewService, blank_form_paths
from immigration_helper.storage import (
    Database,
    PostgresConversationStore,
    PostgresProfileStore,
    PostgresReviewStore,
    PostgresUserStore,
    sync_forms,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the ClearPath API.")
    parser.add_argument("--host", default="127.0.0.1", help="127.0.0.1 keeps it reachable from this computer only")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--secure-cookies", action="store_true", help="required when the site is served over HTTPS")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)
    database = Database(config.DATABASE_URL)
    chunks = ChunkStore(config.CHUNKS_PATH).load()
    forms = sync_forms(database, chunks)
    logging.getLogger(__name__).info("Database ready; %d forms in uscis_form", forms)

    accounts = AccountService(PostgresUserStore(database))
    chats = ChatService(Assistant.build(), PostgresConversationStore(database))
    reviews = ReviewService(FormReviewer(chunks, OfficialForms.load(config.FORMS_DIR)),
                            PostgresReviewStore(database))
    blank_forms = [path.read_bytes() for path in blank_form_paths(config.FORMS_DIR)]
    profiles = ProfileService(PostgresProfileStore(database), blank_forms)
    uvicorn.run(create_app(accounts, chats, reviews, profiles, args.secure_cookies), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
