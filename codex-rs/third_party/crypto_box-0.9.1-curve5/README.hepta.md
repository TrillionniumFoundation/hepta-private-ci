# crypto_box 0.9.1: official Curve25519 5.1 compatibility

Source: https://static.crates.io/crates/crypto_box/crypto_box-0.9.1.crate

Published archive SHA-256: `16182b4f39a82ec8a6851155cc4c0cda3065bb1db33651726a29e1951de0f009`. The package name and
version remain those of the published wrapper. Original license files are
retained.

This repository changes the Curve25519 dependency requirement to the official
`curve25519-dalek = 5.1.0` release and raises the manifest minimum Rust version
to 1.85, as required by that release. The wrapper algorithms, randomness
interfaces, feature selection, and wire formats remain the upstream
implementation. Repository formatting may normalize the vendored Rust files.

The dependency update removes the old Curve25519 package from the resolved
workspace graph. Its advisory and affected-backend scope are documented at
https://rustsec.org/advisories/RUSTSEC-2026-0620.html. This patch adds no advisory exclusions.

Compatibility validation must include the published wrapper test vectors,
standard Ed25519 and X25519 vectors, and valid pre-upgrade signed/encrypted
records. These checks validate the actual resolved dependency graph.

Curve point/scalar types exposed by this wrapper belong to Dalek 5.
Compatibility validation covers this workspace's callers and persisted wire
formats.
