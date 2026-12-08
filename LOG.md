# Project log: ClearPath for Immigration

What I worked on, by date. Hours were logged for the first 7 sessions only.

| Date             | What                                                                                                                                                     | Hours  |
|------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------|--------|
| 11/2/2026        | Chose the project and planned it; created the GitHub repo                                                                                                | 4      |
| 11/5/2026        | Downloaded the USCIS instruction PDFs; built PDF reading and section-aware chunking, with tests                                                          | 4      |
| 11/7/2026        | Built the evaluation set (31 topics, plain and jargon questions); compared keyword search with OpenAI embeddings in Chroma; first answers with citations | 4      |
| 11/14/2026       | Added query rewriting, hybrid search and a form filter (each measured); built the LLM-as-judge; full answer evaluation (95% correct)                     | 4      |
| 11/15/2026       | Checked the judge by hand (87% agreement); fixed a test-set mistake; added held-out questions (92% correct); fixed a chunking bug                        | 4      |
| 11/18/2026       | Built the web chat: FastAPI endpoint and Next.js page                                                                                                    | 4      |
| 11/19/2026       | Prepared the pitch; drew the system design and ERD; designed the PostgreSQL schema for chat history and form review                                      | 4      |
| 11/19/2026       | Built chat history: PostgreSQL in Docker, sign-up and log-in, saved chats with their sources, chat list in the web page                                  | 2      |
| 11/19/2026       | Replaced the fixed pipeline with a search agent (tool calling): follow-up questions and small talk; measured on 88 messages                              | 2      |
| 11/19/2026       | Built form review for Form I-765: reads the fillable PDF, 11 checks with citations, saves only the problems                                              | 2      |
| 11/26/2026       | Built My details: saved details (fake data, no encryption yet) that fill in a blank Form I-765                                                           | 1      |
| 11/26/2026       | Form review, second version: 18 more checks from the instructions (Items 2-4, 6-7, 12, 14-15, 17-25, 28-31, Part 3)                                      | 4      |
| 11/29/2026       | My details also fills state of birth, citizenship, mobile phone and email                                                                                | 1      |
| 12/2/2026        | Agent instructions moved to prompts/clearpath-agent.md; small talk no longer searched; form review accepts only official USCIS forms and checks all four | 1      |
| 12/4/2026        | My details fills all four forms: pick your forms, the shared details show first and each form's own questions appear                                     | 1      |
| 12/4/2026        | My details: form picker drop-down; I-765 reason for applying; who read and filled in the form, with the interpreter's and preparer's details             | 1      |
| 12/4/2026        | My details: physical address, other names ("N/A" when none) and an earlier I-765; a fully saved I-765 now passes the review except the signature         | 1      |
| 12/4/2026        | Check a form: the form opens beside its problems, fix it on the page, Check again, Ask about a problem, download the corrected PDF                       | 1      |
| **Total logged** |                                                                                                                                                          | **42** |
