# Upstream source and local dependency patch

This directory derives from the official faster-hex 0.10.1 crate archive.
Upstream documentation, license files and the package version are preserved
byte for byte. The local manifest changes and Rust import formatting are
documented below.

- Archive: https://static.crates.io/crates/faster-hex/faster-hex-0.10.1.crate
- Archive SHA-256: 04839bdf9d8c10f66806fad16b852fc72aab80873aebc3cb69d85b4fa41543ed
- License: MIT (as declared by the upstream crate)
- Upstream VCS metadata: .cargo_vcs_info.json

## Local difference

The dependency requirement for heapless in Cargo.toml and
Cargo.toml.orig changes from 0.8 to 0.9.4. Cargo.lock, when present,
is resolved for that requirement. Runtime statements and test assertions are unchanged.

Preserve the gix faster-hex 0.10 public API while selecting heapless 0.9.4, which fixes the RustSec 2026 memory-safety advisories affecting heapless 0.8.

The patch is selected explicitly by the owning workspace's [patch.crates-io]
entry. It is a local compatibility patch, not a new upstream crate release.
The newer dependency raises the effective minimum Rust requirement of this local
build; validation uses the repository's pinned Rust 1.96 toolchain.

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
