# Validation plan

Static candidate only; no project, Rust, SQLite, H or science execution has occurred.

Apply the exact five-path PATCH.diff with SOURCE_IDENTITIES.json. The new compact_capacity.rs and compact_capacity_tests.rs were absent from the fixed 9b849 src listing. Existing dependencies, migrations, schema oracle, codecs and external authority flags are unchanged.

Run the repository's original gates from codex-rs:
```sh
just fmt
just test -p codex-hepta-memory
```

Three authored normal lifecycle cases cover healthy multi-operation reserve, the last ordinary/atomic completion rows and exact replay; both writers' refusal to exceed the old reader cap on existing full committed history; and non-increasing progress without new obligations on existing reserve debt. All three reopen through CognitiveStore and the exact bound lease to compare the whole snapshot.

The tests intentionally use valid historical fixtures via the existing codec to avoid thousands of public transaction/replay cycles. No fixture contains more than 4096 compact rows. They do not simulate process faults, use network resources, or assert the legacy debt is repaired.

The existing owner/fence/CAS/expiry and original functional suite remain necessary gates. This package does not broaden to all-features or full-workspace tests. Preserve actual outcomes and any formatting-derived source identities; do not infer success from static patch replay.
