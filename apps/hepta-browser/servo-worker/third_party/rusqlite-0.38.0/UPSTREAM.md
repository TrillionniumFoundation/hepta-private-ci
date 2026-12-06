# Upstream source and local dependency patch

This directory derives from the official rusqlite 0.38.0 crate archive.
Upstream documentation, license files and the package version are preserved
byte for byte. The local manifest changes and Rust import formatting are
documented below.

- Archive: https://static.crates.io/crates/rusqlite/rusqlite-0.38.0.crate
- Archive SHA-256: f1c93dd1c9683b438c392c492109cb702b8090b2bfc8fed6f6e4eb4523f17af3
- License: MIT (as declared by the upstream crate)
- Upstream VCS metadata: .cargo_vcs_info.json

## Local difference

The dependency requirement for libsqlite3-sys in Cargo.toml and
Cargo.toml.orig changes from 0.36.0 to 0.40.0. Cargo.lock, when present,
is resolved for that requirement.

Preserve the Servo and sea-query-rusqlite 0.38 public API while selecting the patched bundled SQLite native library for RUSTSEC-2026-0459, and SQLCipher 420 for RUSTSEC-2026-0502.

The patch is selected explicitly by the owning workspace's [patch.crates-io]
entry. It is a local compatibility patch, not a new upstream crate release.
The newer dependency raises the effective minimum Rust requirement of this local
build; validation uses the repository's pinned Rust 1.96 toolchain.

`Session::diff` checks the optional error-message pointer returned by SQLite
before decoding it. An error without an allocated message retains its SQLite
error code with no message; an allocated message is decoded and freed once.
The local session regressions cover a denied source query without a message,
errors for a missing source schema and an incompatible table, and a successful
changeset containing the exact row values.

## Repository formatting

The repository's `just fmt` command formats the vendored Rust files with
`imports_granularity=Item`. It expands and orders imports while retaining
their visibility, aliases and conditional attributes; it also applies the
owning crate's normal rustfmt layout. Executable behavior, protocol contracts
and test expectations are unchanged. These local formatted files are not
byte-identical to the upstream archive. The archive checksum above records
the original source separately from these documented local adaptations.

## Maintenance

Remove this local patch when the parent dependency accepts an upstream release
with the fixed dependency. Any upstream version change must retain its published
archive checksum and license and rerun the original crate tests, the affected
first-party tests and the dependency audit.
