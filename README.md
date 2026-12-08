# ClearPath for Immigration

> **Disclaimer:** This project is a class project, not legal advice. Always confirm answers
> against the official instructions on [uscis.gov](https://www.uscis.gov) or with an immigration attorney.


CS 452 Final Project Report · Miguel Espinoza · December 2026

## Project summary

ClearPath is a web app that helps people with USCIS immigration forms. Users
ask questions in their own words and get answers only from the official instructions, with the page each answer
came from. They can also check a filled-in form for mistakes before mailing it, and save their details once to fill
in blank forms.

## Diagrams

### Architecture

![Architecture](docs/images/architecture.png)

The web page (Next.js) talks only to the API (FastAPI, Python). The API keeps no state between requests: users,
login sessions, chats, form-check results and saved details are all in PostgreSQL. The instruction passages and
their embeddings are read and written by a separate one-time step and stored in Chroma, a vector database.

### Database design

![Database design](docs/images/database-design.png)

user_profile has 64 detail columns; the diagram shows 6 of them. The full schema is in
[db/schema.sql](/db/schema.sql), and every change after the first version is a script in
[db/migrations/](/db/migrations). There are plans to optimize this schema.

| Table         | One row per                  | Main rule                                                                                                     |
|---------------|------------------------------|---------------------------------------------------------------------------------------------------------------|
| app_user      | account                      | email is UNIQUE and stored lowercase; only a password hash is stored                                          |
| user_session  | logged-in browser            | only the SHA-256 hash of the cookie token is stored, with an expiry date                                      |
| conversation  | chat                         | belongs to one user                                                                                           |
| message       | question or answer           | role is `user` or `assistant`; only assistant rows have reply_type, search query and cost (CHECK constraints) |
| citation      | source shown under an answer | primary key (message_id, position); keeps a copy of the label the user saw                                    |
| uscis_form    | form                         | form_id must look like `I-485` (CHECK with a regular expression)                                              |
| uploaded_form | form check                   | the file itself is never stored, only its name                                                                |
| form_issue    | problem found in a form      | stores where the problem is, never the value the user typed                                                   |
| user_profile  | user                         | user_id is the primary key, so each user has at most one set of saved details                                 |

Every table that belongs to a user uses `ON DELETE CASCADE`, so deleting an account deletes all of its data.

## Demo

> Demo video: *https://youtu.be/J7YX9K6B1nI*

## What I learned

1. **Decide what not to store.** My first design kept uploaded PDFs on disk. I changed it so the file is read in
   memory and only the list of problems is saved, with a location like "Part 2, Item 22" and never the value. Data
   you don't keep can't leak.
2. **A schema keeps changing even if you think you have the best schema.** Docker runs `schema.sql` only when the database is empty,
   so every later change needed a migration script. I wrote 7 (for example `001_reply_type.sql`). Keeping them in
   order is what lets an old database catch up.
3. **Put rules in the database, not only in the code.** UNIQUE on the email, CHECK constraints on the message role
   and on formats like the A-Number (9 digits), and `user_id` as the primary key of `user_profile`. They still hold
   if a bug in the code or two requests at the same time try to break them.
4. **One wide table is easy at first, then hard to change.** `user_profile` grew to 64 columns as I added the
   details of each form. Next time I would split it: one table for each person (applicant, interpreter, preparer)
   and one for addresses, because the interpreter and the preparer have the same 9 columns.

## Does the project integrate with AI?

Yes. AI is a central part of the chat:

- **Embeddings.** The four instruction PDFs are split into 466 passages, and each passage is turned into an
  embedding with OpenAI's text-embedding-3-small. These are stored in Chroma. A question is matched to passages by
  meaning, so "green card" can find "adjustment of status".
- **A search agent.** OpenAI's gpt-4.1-mini decides whether a message needs a search, rewrites the question in the
  words of the instructions, searches, and answers only from the passages it found. This is retrieval-augmented
  generation (RAG).
- **Checks in code.** Every reply comes back as structured JSON with the IDs of the passages it used. Code checks
  that those passages came from this message's search, and replaces an answer with no valid source.
- **Evaluation.** A stronger model, gpt-4.1, grades 91 test messages. 94% of the answerable questions were correct.

Check a form and My details don't use AI. They are fixed rules taken from the instructions, so they are free and
give the same result every time.

## How I used AI to build the project

- **Claude Code was my coding agent.** I gave it my design rules in a CLAUDE.md file, and it followed them in every change.
- **I made the design decisions.** I drew the system design and the ERD on a whiteboard first, and agreed on each
  database decision before the code was written.
- **Tests against the real database.** AI wrote tests that run the real SQL against PostgreSQL in a throwaway schema
  for each test, so a SQL mistake fails a test instead of reaching a user.
- **Measuring.** AI ran the evaluations and the cost measurements, and tested the web page in a browser.

## Why this project is interesting to me

Immigration paperwork is stressful and confusing, and one mistake can delay a case for months. The instructions
are long and full of legal words, and many of the people who need them are not native English speakers. I wanted
to build something that gives a clear answer with the official source, and says "I don't know" instead of guessing.

## Failover, scaling, performance, authentication and concurrency

### Failover

ClearPath runs on one computer today, so there is no second server to fail over to. What it does now:

- **The database survives restarts.** PostgreSQL runs in Docker with a named volume, so stopping or removing the
  container keeps the data.
- **A failed answer saves nothing.** If OpenAI fails, the error is logged and the page gets a 502 with a general
  message. The question and answer are saved only after the answer is ready, in one transaction, so a chat never
  has a question without its answer.
- **The vector index can be rebuilt.** Chroma is built from `data/index/chunks.jsonl`, and it is rebuilt by itself
  when the passages change.

Before real users, I would use a managed PostgreSQL with a standby copy and daily backups.

### Scaling

- **The API keeps no state between requests.** Everything is in PostgreSQL, so several copies of the API could run
  behind a load balancer.
- **The next step is a connection pool.** Each request opens its own connection now; with many users I would use a
  pool (psycopg_pool) so connections are reused.
- **Vectors.** The index is small (466 passages), so each API copy can load it. For many more documents, I would
  move it to a shared vector database or to PostgreSQL with pgvector.
- **Cost is the real limit.** Every message is paid with my OpenAI key, so before going online I would add a daily
  limit per user. The data is already there: each assistant message stores its cost and time.

### Performance

- **Indexes follow the queries.** Each index matches one page:
  - `conversation (user_id, updated_at DESC)`: "my chats, newest first"
  - `message (conversation_id, created_at)`: load one chat in order
  - `uploaded_form (user_id, uploaded_at DESC)`: my form checks
  - `form_issue (upload_id)` and `user_session (user_id)`
- **No query per message.** Loading a chat takes 3 queries (the chat, its messages, its citations), not one query
  for each message.
- **The slow part is the model, not the database.** A chat visit costs about $0.01, and an answer needs 1 to 3 model
  calls. The database work for one message is a few small queries.

### Authentication

- **Passwords** are hashed with scrypt (salted, slow on purpose). The plain password is never stored.
- **Same answer for wrong email and wrong password.** Both give the same error and take the same time, so the login
  form can't show who has an account.
- **Every query checks the owner.** Chats, form checks and saved details are always read with `WHERE user_id = …`.
  Someone else's chat returns 404, the same as a chat that doesn't exist.


### Concurrency

- **One transaction per unit of work.** Each `with database.connect()` block is one transaction: it commits at the
  end and rolls back on an error. A question, its answer and its citations are saved together or not at all.
- **Requests run in parallel.** FastAPI runs each request in its own thread with its own connection, so users don't
  wait for each other.
- **The database settles races.** If two people sign up with the same email at the same time, the UNIQUE constraint
  lets only one succeed. The other gets a 409 error: "An account with this email already exists." Saving details uses `INSERT … ON CONFLICT
  (user_id) DO UPDATE`, so two saves at the same time can't create two rows.
- **Ownership is checked in the same statement.** Adding to a chat runs `UPDATE conversation … WHERE
  conversation_id = … AND user_id = …` inside the save transaction, so the check and the write can't be separated.

## Project log

What I worked on, by date: [LOG.md](../LOG.md).

## Sharing

no, don't share
