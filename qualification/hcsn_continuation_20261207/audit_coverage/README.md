# Audit evidence encoding

The complete tree and entrypoint ledgers are retained as JSON gzip files to avoid duplicating large text inventories. Decompress each `.json.gz` to the corresponding `.json` name to recover the exact original JSON bytes. `MANIFEST.json` records the original inventory identities; the audit does not require treating every path as a manually reviewed source file. `COVERAGE_AND_BLOCKERS.zh.md` states the exact coverage levels and their limitations.
