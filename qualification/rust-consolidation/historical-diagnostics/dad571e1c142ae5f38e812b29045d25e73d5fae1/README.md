# Retained historical diagnostic source

Source commit: `dad571e1c142ae5f38e812b29045d25e73d5fae1`
Source ref: `test/pon-fleet-baseline-diagnostic-20261010`

The original commit changes only a diagnostic workflow. At runtime it would save old owner bytes, inject temporary begin/ok logging around the pinned release.rs operations, format that one diagnostic source, run the old full Fleet target through the existing Bazel wrapper and preserve all raw differences/failures. Its own scope explicitly disclaims delivery as a fix or final-source acceptance.

## Retention

The files below preserve the complete original byte streams. Their original modes and object identities are recorded in MANIFEST.json. Archival files use mode 100644 and live outside the active workflow and script locations.

| Original path | Bytes | Git blob |
| --- | ---: | --- |
| `.github/workflows/pon-baseline-repair-stage.yml` | 6529 | `a8527fa67d7c7e5114f56d456588391687f47d7c` |

## Execution boundary

The temporary source instrumentation has not been applied or executed in this consolidation review. No current Rust change or Fleet test result is claimed; preserve the workflow as inert historical source.

The fixed-source workflow and its embedded commands were read as source. They were not run by this consolidation review. Their authored assertions, expected counts and diagnostic labels do not constitute current execution evidence.
