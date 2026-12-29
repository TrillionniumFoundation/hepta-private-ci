# Bounded read-only RS46 cache snapshot

[已实现] The added read_cached_rows API takes one codeword identity, up to six ordered contracts with operation pins, a wire byte limit and a deadline. It reserves for every requested wire before observing one read-only SQLite transaction. Only returned bytes are retained. Missing manifest or payload leaves a slot empty. The caller still performs repair, full version checks and tensor checks. No implied retention, authority or change to consensus is introduced.

[已验证] Seven Rust selectors passed on the pinned development branch. The partial fixture returned 0, 1 and 4 rows as the cache grew. The previously returned row remained unchanged. A 1,427-byte limit and expired deadline were rejected. Standalone comparison against the older program verifies that all 124 transfer reports and all 32 release observations agree. The original frame count and byte arithmetic are in the preceding phase.

Use `sha256sum --check SHA256SUMS` then `python3 -IBO verify.py | cmp - verified.json`. Native replay at the public commit uses `cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --test rs46_loopback_matrix -- --test-threads=1 --nocapture`. No test measured multiple simultaneous writers, WAN transfer, real hit rates, or production deployment.
