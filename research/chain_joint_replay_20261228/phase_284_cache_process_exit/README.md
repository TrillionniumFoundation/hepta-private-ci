# RS46 release switching across process exit

[已验证] 32 distinct child process IDs, one per release selection. The parent reads the client cache after every exit. On a miss a child stages four provider rows and serves them through configured or signed-discovery loopback sockets. On a hit the fixture derives its expected pins and reference tensor but stages no providers. All 22 hits were recovered from the existing SQLite file. No previous in-memory lookup or listener survives. The 32 switch records and 32 corresponding transport records match the same-process experiment. A separate rerun also reproduces the earlier 156 records.

[已验证] The four application totals in path order are 5,712, 8,568, 13,128 and 19,692 bytes. The release order and meaning of the route charges are unchanged. Application request sizes are calculated, response sizes are observed, and network and filesystem overhead is excluded.

Run `sha256sum --check SHA256SUMS` and `python3 -IBO verify.py | cmp - verified.json`. For native replay use `cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --test rs46_loopback_matrix process_reopen_preserves_release_selection -- --exact --nocapture`. Its opt-in child is invoked by the parent only. No machine reboot, independent operator availability, on-device serving readiness, production adoption or large-model throughput is claimed.
