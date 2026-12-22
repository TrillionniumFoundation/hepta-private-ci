# Retained historical diagnostic source

Source commit: `bb813345a214c52767ac544230d6a475d51e8509`
Source ref: `test/hepta-musl-helper-normal-20261103`

The complete 115861-byte workflow has been read. It retains original case lists and budgets and adds configured aquery/cquery inspection of the Exec helper. The metadata reader verifies the exact original reader hashes, parses Rustc arguments, checks helper versus libtest roles, declared non-inherited runfile environment, target ABI/profile, stable configured ELF bytes and the native reader's recorded binary identity. It does not itself build or invoke test/helper binaries. Each metadata phase is bounded to 300 seconds, with 45 seconds reserved to stop only its own query client group and write receipts.

## Retention

The files below preserve the complete original byte streams. Their original modes and object identities are recorded in MANIFEST.json. Archival files use mode 100644 and live outside the active workflow and script locations.

| Original path | Bytes | Git blob |
| --- | ---: | --- |
| `.github/workflows/hepta-pinned-normal-musl-helper.yml` | 115861 | `a520fa227ea555660107b61e52dfdd8b940757a0` |

## Execution boundary

All native cases, probes and reader imports in the archived workflow remain unexecuted by this consolidation review. Authored PASS checks, timeout boundaries and expected hashes do not grant current qualification.

The fixed-source workflow and its embedded commands were read as source. They were not run by this consolidation review. Their authored assertions, expected counts and diagnostic labels do not constitute current execution evidence.
