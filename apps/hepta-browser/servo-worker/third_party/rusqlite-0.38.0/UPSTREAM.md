# Upstream source and local dependency patch

This directory contains the official rusqlite 0.38.0 crate archive.
The Rust source, tests, upstream documentation, license files and package version
are preserved byte for byte.

- Archive: https://static.crates.io/crates/rusqlite/rusqlite-0.38.0.crate
- Archive SHA-256: f1c93dd1c9683b438c392c492109cb702b8090b2bfc8fed6f6e4eb4523f17af3
- License: MIT (as declared by the upstream crate)
- Upstream VCS metadata: .cargo_vcs_info.json

## Local difference

Only the dependency requirement for libsqlite3-sys in Cargo.toml and
Cargo.toml.orig changes from 0.36.0 to 0.40.0. Cargo.lock, when present,
is resolved for that requirement. No Rust code or test assertion changes.

Preserve the Servo and sea-query-rusqlite 0.38 public API while selecting the patched bundled SQLite native library for RUSTSEC-2026-0459, and SQLCipher 420 for RUSTSEC-2026-0502.

The patch is selected explicitly by the owning workspace's [patch.crates-io]
entry. It is a local compatibility patch, not a new upstream crate release.
The newer dependency raises the effective minimum Rust requirement of this local
build; validation uses the repository's pinned Rust 1.96 toolchain.

## Maintenance

Remove this local patch when the parent dependency accepts an upstream release
with the fixed dependency. Any upstream version change must retain its published
archive checksum and license and rerun the original crate tests, the affected
first-party tests and the dependency audit.
