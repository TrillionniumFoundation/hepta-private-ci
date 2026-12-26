# Matrix SQLite 0.20.1 integration

The active crate is imported from the published Matrix SQLite 0.20.1 archive.
HEPTA-PATCH-PROVENANCE.json records its crates.io checksum and the retained local
runtime adaptation. The 0.19.1 directory and its historical receipts remain
unchanged.

The SQLite initialization adaptation is carried forward from the existing
0.19.1 integration. It moves the same store-cipher library calls onto Tokio's
blocking executor, keeps a process-wide limit of four workers, and lets only
the awaiting async owner publish an optional encrypted export to SQLite.
Waiting for capacity is cancellable. A worker that has started retains its
permit and owned secret until completion. The original error mapping and
zeroizing ownership remain intact.

The published 0.19.1 and 0.20.1 initialization methods differ only in comment
wrapping. The retained helper is copied byte for byte. No SQL migration,
storage format, cryptographic parameter, or application startup deadline is
changed by this local adaptation. All other published Rust implementation
files are kept, subject only to the repository formatter.

Both Cargo.toml and Cargo.toml.orig retain the original integration's exact
rusqlite requirement of =0.41.1. The current workspace lock already resolves
rusqlite 0.41.1; restoring this constraint does not re-resolve or change the
lockfile. The four runtime adaptation files described above remain unchanged.

Runtime, migration, Cargo/Bazel lock, lint and dependency-audit results are
recorded separately. This source record alone does not claim a passing test.
