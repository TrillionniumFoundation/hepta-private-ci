# Fixed Chain crypto-primitives manifest compatibility

This directory is copied from TrillionniumFoundation/Trillionnium-Chain at
878b8f9bbdd03b642ff9745283126232fa83210e,
trillionnium/crates/trnm-crypto-primitives. Cargo.toml.orig preserves the
upstream manifest; UPSTREAM_PROVENANCE.json records every original file and
the upstream root MIT license. Every Rust implementation, test and example
file is retained byte for byte.

The only upstream-file edits are in Cargo.toml: resolve the inherited 2021
edition and MIT license literally, align the exact zeroize constraint to the
workspace's existing 1.9.2, and keep trnm-protocol on the same original exact
Git URL/revision. The protocol crate is not copied or given a second source
identity. Features, default features, APIs, algorithms, constants, optional
OpenSSL support and test code are unchanged.

Keep zeroize 1.9.2: upstream RustCrypto PR1592 links security advisory
GHSA-pfv9-jv8r-j7rg for the fallback memory access fixed in this version.
Changing only this manifest avoids restoring zeroize 1.9.1 or rewriting a
cached dependency. Re-audit this patch when the Chain revision changes.

This remains an external dependency replacement, not an added workspace
member. Some upstream examples and interoperability tests reference sibling
Chain/formal fixtures; they remain unchanged and are not claimed to have been
run from this standalone copy. Consumer qualification and regenerated Cargo
and Bazel lockfiles must verify the actual integration.
