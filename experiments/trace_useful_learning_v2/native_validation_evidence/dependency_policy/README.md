# Actual dependency policy check

The all-features Cargo graph passed advisories, licenses, bans and sources with
`cargo-deny 0.20.2`, the unchanged repository policy and the patched lock. The
repository tracked-advisory check and its Python unit tests also passed. The
original GitHub Actions wrapper was not run locally.

The initial frozen attempt correctly failed because the local cache lacked
locked crates. A normal `cargo fetch --locked` populated that cache, followed by
the same frozen policy check. Both attempts are retained. No policy exception or
ignore was added. Exact log hashes, inputs and command exit codes are in
`result.json`; gzip files retain the original bytes.

The large policy log is divided into 256 KiB raw-byte parts. Decompress each
part and concatenate in the manifest order to reconstruct the exact original
JSON-lines log. No diagnostic is dropped. Every stored blob is below 512000 bytes.
