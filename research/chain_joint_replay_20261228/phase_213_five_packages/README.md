# Five packages on caa24109

**Verified in development.** The standalone branch at d31eb58b68d3af28d5ae566283c0b9331c0f2442 contains the exact 95 paths from field206 and combined206 atop caa241095262e045e09579f432bddcd15f311e22. The combined candidate carries 60 upstream changes, 42 added. The harness read mode and bytes for all 22,935 index entries before and after the test run. Its Git tree matches the published commit. Three Cargo sources remain on 878b8f9bbdd03b642ff9745283126232fa83210e.

The first command built the native CLI in 368 seconds. It passed a second copy of an option supplied by the recipe and stopped with exit 2 before testing. Both runs are retained. The corrected invocation used the same tree and two test threads with retries disabled. Nextest reported 1,062 passes, 39 skips and two slow tests across 40 binaries in 208.400 seconds, excluding compilation. The exact set of binary and test names equals the disjoint union of the previous four packages' 714 and the Cell package's 348. Evidence comes from a single host. No CI result was listed in the attached snapshot.

Run `sha256sum -c SHA256SUMS` and `python3 -IB verify.py` after extracting replay.zip. The verification checks the saved receipts and identities. The two ASCII payloads are base64 of zlib-compressed UTF-8 JSON with home paths redacted. The original run scripts document the machine-specific input layout. For a new native run, start at the pinned commit with the matching Rust 1.96.0, just 1.58.0, nextest 0.9.154, local pinned Cargo dependencies and a fresh external target directory.

```sh
cd codex-rs
export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 RUSTUP_TOOLCHAIN=1.96.0
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 NEXTEST_TEST_THREADS=2
cargo +1.96.0 build --locked --offline -j 2 -p codex-cli --bin codex
just test --locked --retries 0 -p codex-hepta-neuron -p codex-hepta-learning-ledger -p codex-hepta-ndu -p codex-hepta-bellman-operator -p codex-hepta-agentd
```

The shutdown fixture changes in 118c65e6 are absent from this candidate. A single clean pass cannot establish long-term disk reliability. CI, locked Bazel qualification and independent host consumption require separate receipts on the same release. Production is held.
