# Five-package integration on a0e00d6d

**[Verified]** Hepta candidate 0ac9099a807886765a844fd4fbc2c0fb7468575a has Git tree a19ed0d9a56d10d7a803cd98c7924b38bb19dc98. Its only parent is a0e00d6dfe7769f4cb526f368143fc8ea89d06aa. Relative to that parent the changes combine the previous 95 files and two shutdown fixtures. The intervening 63 upstream files do not overlap. Mode and byte checks cover all 22,997 index entries on both sides of the build and test run. The three Chain dependencies are pinned to 878b8f9bbdd03b642ff9745283126232fa83210e.

CLI build time was 9m36s. The five-package run reported 1,062 passes with retries disabled, 39 skipped, one slow test, 40 binaries and 219.401 seconds of execution. The exact binary-and-name set equals the earlier five-package run on d31eb58b. The log digest before replacing home paths is 9fd53fd740dda45d1e5d607b21220553f188e48cb61da884755cc78e06dea2cc. A separate scan observed 44 executable artifacts under debug/deps. It includes helper programs and is not the count of executed test binaries. The ordinary driver is retained for a separate explicit run.

The fresh CI status query returned four empty lists. It gives no passing CI evidence. No merged configuration, production activation, peer independence or autonomous model promotion follows from this run.

Run `sha256sum -c SHA256SUMS` and `python3 -IB verify.py` in the extracted archive. The two zb64 files are base64 of zlib-compressed UTF-8 JSON. For a new run, check out the pinned commit and use a fresh target, Rust 1.96.0 and prepared offline dependencies. The attached machine scripts document the actual staging layout.

```sh
cd codex-rs
export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 RUSTUP_TOOLCHAIN=1.96.0
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_BUILD_JOBS=2 NEXTEST_TEST_THREADS=2
cargo +1.96.0 build --locked --offline -j 2 -p codex-cli --bin codex
just test --locked --retries 0 -p codex-hepta-neuron -p codex-hepta-learning-ledger -p codex-hepta-ndu -p codex-hepta-bellman-operator -p codex-hepta-agentd
```
