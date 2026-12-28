# Locked source graph amendment V2

The first metadata-only preparation stopped at `same_normalized_locked_edges`, before the destination leaf was created and before any Cargo/model invocation. The V1 scripts, original stdout/stderr, full lock diagnostic, and the two successful source commits remain preserved under `native-ridge-producer-evidence/compile-plan-v2`.

The already frozen 27-package three-crate lock is a selected subgraph of the 1,525-package original workspace lock. All package names, versions, sources and checksums match. Resolving dependency identities shows exactly these original-workspace edges outside the selected package set:

| Source package | Dependency | Version |
| --- | --- | --- |
| crypto-common | rand_core | 0.6.4 |
| digest | subtle | 2.6.1 |
| generic-array | zeroize | 1.9.1 |
| serde_json | foldhash | 0.2.0 |
| serde_json | indexmap | 2.14.2 |
| sha2 | sha2-asm | 0.6.4 |

No leaf edge is new; no edge whose endpoint lies in the selected 27-package set is removed. The successor verifies exact equality after projection onto that selected set and independently requires precisely the six listed omissions. It records the complete original edges and omitted edges per package. It explicitly reports full graph equality as false. This does not establish identical enabled features or identical binaries between the three-crate leaf and full workspace.

Neither Cargo.lock, Cargo.toml dependency declarations, API commit, numerical wrapper, toolchain, compiler command, nor call budgets change. The two template byte pins remain exact. The eventual compiler still uses ordinary `--locked --offline`; no dependency resolution is rewritten to pass this check.

Separately, a prior metadata precheck found that the root `build/` ignore rule hid the four new build-support files. Those byte-identical files were moved to `compile_support/`; no ignore rule was changed. That first failure preceded format/commit/prepare/build. Both metadata failures are not failed model or solver attempts.

The final compile plan is prepared under `compile-plan-v3`. A successful preparation authorizes no compilation by itself: the complete final source, exact invocation, and source binding are still subject to root review before the sole registered compiler run.
