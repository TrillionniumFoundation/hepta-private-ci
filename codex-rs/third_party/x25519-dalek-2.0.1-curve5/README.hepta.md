# x25519-dalek 2.0.1: official Curve25519 5.1 compatibility

Source: https://static.crates.io/crates/x25519-dalek/x25519-dalek-2.0.1.crate

Published archive SHA-256: `c7e468321c81fb07fa7f4c636c3972b9100f0346e5b6a9f2bd0603a52f7ed277`. The package name and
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

Trailing whitespace is normalized in the upstream LICENSE and CHANGELOG.
Their wording is unchanged.
