# shinsa-tori

This project collects Japanese kyudo shinsa information for Kyudo Tori.

## Data pipeline
- Keep the pipeline stages separate: spiders download source files, the extractor parses them, the transformer normalizes records, and the loader writes to the database. As a rule, all data reaches the database through the loader. The 9 existing spiders that write directly to the database are legacy exceptions: new spiders must not follow that pattern, and changes to an existing one should move it toward the loader flow.
- Preserve intermediate artifacts so each stage can be inspected and rerun independently.
- Never silently overwrite, drop, or duplicate source data. Report filename collisions and ambiguous records instead of guessing.

## File identity
- The filename identifies the source document; the folder identifies the pipeline stage.
- A raw CSV must use the same basename as its source PDF, changing only the extension.
- Preserve source traceability fields such as `file_name` and `url_hash`, plus page, table, and row information when available.

## Source information
- Overview tables, detail PDFs, and individual event notices are different information stages. Do not treat an overview or detail PDF as a complete individual event notice.
- Do not invent missing dates, locations, ranks, deadlines, or other event details. Missing source information stays missing until a later source provides it.

## Safety
- Never read, print, or commit `.env` files, credentials, or other secrets.