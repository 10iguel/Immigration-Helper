# Source documents

Official USCIS documents used for retrieval. USCIS updates these PDFs, so record the
edition date printed at the bottom of each page when downloading — answers cite that edition.

Save the PDFs in `data/forms/`.

Each form has two PDFs: the fillable **form** (field names, used later by the document vault) and
the **instructions** (the guidance text, used for retrieval).

| Form | Form PDF | Instructions PDF | Source | Edition date |
|---|---|---|---|---|
| I-130 (Petition for Alien Relative) | `i-130.pdf` | `i-130instr.pdf` | https://www.uscis.gov/i-130 | 04/01/24 |
| I-131 (Travel Document) | `i-131.pdf` | `i-131instr.pdf` | https://www.uscis.gov/i-131 | 01/20/25 |
| I-485 (Adjustment of Status) | `i-485.pdf` | `i-485instr.pdf` | https://www.uscis.gov/i-485 | 09/18/26 |
| I-765 (Employment Authorization) | `i-765.pdf` | `i-765instr.pdf` | https://www.uscis.gov/i-765 | 08/21/25 |
| USCIS Glossary (for jargon / query expansion) | — | — | https://www.uscis.gov/tools/glossary | _TBD_ |

`data/personal/` holds the user's own documents for the vault and is git-ignored.
`data/index/` holds the generated vector store and is git-ignored.
