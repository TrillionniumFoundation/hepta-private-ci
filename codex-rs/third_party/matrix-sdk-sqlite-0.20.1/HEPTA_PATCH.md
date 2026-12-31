# Matrix SQLite 0.20.1 compatibility vendor

This directory vendors the official `matrix-sdk-sqlite 0.20.1` crate so the
workspace can keep Matrix and SQLx on one `rusqlite` / `libsqlite3-sys` graph.

The only manifest change from the published crate is pinning `rusqlite` to
exactly `0.41.1`, matching the existing SQLx alignment. Rust sources and SQL
migrations are the upstream 0.20.1 bytes.

This upgrade is required by:

- RUSTSEC-2026-0699
- RUSTSEC-2026-0700
- RUSTSEC-2026-0701
- RUSTSEC-2026-0702
- RUSTSEC-2026-0703
- RUSTSEC-2026-0704

The previous `matrix-sdk-sqlite-0.19.1` vendor remains in tree as historical
compatibility evidence and is no longer selected by the workspace patch.
