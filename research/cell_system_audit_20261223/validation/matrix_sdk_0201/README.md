# Matrix SDK 0.20.1 maintenance handoff

This frozen delivery changes exactly four repository paths, based on f0a6bed3a22f72d8d12ca9b5ccf98bed40cf116f. Parent integration is separate.

- Pin Matrix SDK 0.20.1, remove three obsolete compatibility patch declarations, and retain the SQLx SQLite compatibility patch.
- Adapt the wrapper to the upstream always-initialized optional event cache handle.
- Preserve all historical vendored sources and migration files.
- Regenerate both Cargo and Bazel dependency locks through their real tools.

## Actual gates

CI-equivalent cargo-deny 0.19.0 all-features check passed. The existing no-suppression policy guard and six guard tests passed. Actual just bazel-lock-update passed. SDK and daemon just test V3 passed all 134 tests with zero skipped. The two earlier sparse-checkout compile failures remain in the evidence bundle. No candidate source changed between those attempts.

Scoped just fix, just fmt and git diff --check passed. Clippy's unrelated baseline clone removal was captured and reverted. Formatting changed only two line-wrapping sites in the SDK source; RUSTFMT_ONLY.diff preserves the complete difference from the tested bytes. No tests were rerun after fix/fmt, as required by the repository instructions.

The source directory contains the final formatted files. PRETEST_CANDIDATE files inside raw evidence are historical and are not the final delivery.

## Limits

No real Synapse E2E, production migration, full workspace test suite, or Bazel compilation was performed. Existing warnings remain visible. No advisories were exempted. Parent owns final GitHub publication and newer-parent integration.
