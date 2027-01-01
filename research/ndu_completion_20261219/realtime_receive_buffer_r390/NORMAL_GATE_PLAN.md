# Normal gate plan — UNRUN

## Scope and exact source

Repository: TrillionniumFoundation/hepta-private-ci.
Base commit: 2fd2ced96fead51c789628a6adb7706126c5c817.
Apply only the complete three guarded before files and three absent new files in SOURCE_IDENTITIES.json / COMPLETE.patch. The other codex-rs sources and complete Cargo.lock remain pinned to this base; a later branch must separately verify applicability rather than inherit base test results.

The changes are exclusively within codex-api. Full methods before/after, shared constants and Responses re-export are included. Cargo.toml, Cargo.lock, rust-toolchain.toml, root AGENTS, justfile, runner, shell adapter, nextest config and format.py original bytes are included as contracts. No normal runner is replaced.

## Commands, in order

From the exact isolated full checkout:

1. `just test --locked -p codex-api`
2. `just test --locked -p codex-websocket-client`
3. `just fix --locked -p codex-api`
4. `just fmt`

Both complete test gates must finish successfully before FIX/FMT. No post-FIX/FMT test rerun. Preserve the repository's nextest local profile, inherited retry=1, no-fail-fast, default timeout and all existing tests; no custom filter or feature/lock/sandbox change. The websocket-client gate is the existing adjacent transport gate, not a substitute for codex-api's real pump tests.

AGENTS requests normal Rust verification, while the current explicit delegated scope is SOURCE_ONLY: Root owns the eventual real gates. No test has been run here. No new H request or environment is emitted by this packet. Full source, command stdout/stderr, actual terminal identity, tested and final source hashes must accompany later gate results.

The seven new tests use only loopback TCP and local channels. They do not contact a provider, produce science results or alter real user audio. The timeout of ten seconds is a regression watchdog, not a production deadline or an excuse to skip a failed case. The byte tests intentionally exercise the existing 64MiB logical limit; the normal owner must provide real memory/disk capacity without weakening any existing resource admission floor.

All pre-existing methods tests remain registered under the same names. Only their channel fixture construction and one close injection are adapted to the production queue. The Responses buffer behavior is unchanged: its constants now re-export the same private shared values. The normal API test covers that existing response code too.

## Verification performed in this source-only package

Only text/pin/OID/ordered path/patch metadata checks are permitted and recorded in STATIC_CHECKS.json. These are saved-source checks, not Rust parsing, compilation, test execution or formal proofs of all concurrency schedules. No ordinary Git refs are changed.
