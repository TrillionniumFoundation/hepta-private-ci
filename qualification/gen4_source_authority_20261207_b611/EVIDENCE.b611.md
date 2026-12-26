# Bounded gen4 native evidence

The complete source stack is e790b69338581b6727f03710c3660bded9280a01 with codex-rs tree 0544ca346a579caa1a337962a0c2027ff78456b6. Sixteen review slices are coupled; only their complete combination has qualification.

[EVIDENCE.b611.tar.xz](EVIDENCE.b611.tar.xz) is 9,392,960 bytes, SHA256 9dee4c1ed54d1f7c0f03bd84a2e5e7e514dc5071db1c6c01042003eec0e5bff0. The manifest covers 4,805 files and 148,410,056 expanded bytes. The archive also contains the manifest itself. Every chunk and every manifested file was verified after independent readback, in addition to verification on the original host.

Memory: 15 passed / 308 skipped. Qualified complete native round: 11 passed / 0 skipped. Additional publication-to-observation revocation: 1 passed / 7 skipped, with production source byte-identical to the complete native round. These qualified native cases execute 32 actual fits and 44 publication requests, including their rebuilt ancestors. All earlier failed, interrupted, and timed-out work is retained separately.

The original C 20-second contract remains failed. Fresh later instances use an initial 60-second contract, without extending any old grant. The product entry deadline remains 10 seconds; publication and observation require two complete independent entries. The 180-second test-only watchdog covers expiry controls and does not change production deadlines.

After intended tests, scoped just fix and just fmt both exited 0. Exact repository rustfmt replay of 36 frozen Rust files equals the delivered source; five pre-style non-Rust files are unchanged. No tests were rerun after formatting. Raw warnings are retained.

The archive preserves original clocks, all test source freezes, actual synthetic databases, training journals, independent witnesses, actual ACKs, signed CURRENT, candidate payloads, control outcomes, and available drivers. Build caches and rebuildable test binaries are excluded. No user credentials or signing private keys were exported.

This qualifies only the authored gen3(A+B) to gen4(A+B+C) seam and fresh three-owner parent use. Memory owners remain alive across Artifact-owner and C-journal reopen. There is no arbitrary recursion, gen5, independent Evaluation, adoption, Proof-of-Useful-Work, or settlement claim. See [README.zh-CN.md](README.zh-CN.md) for failures, timing scopes, trust boundaries, and remaining blockers.
