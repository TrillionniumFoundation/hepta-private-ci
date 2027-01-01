# Runtime WSP source CI: original run terminal evidence

- Source commit: `e8ca503341bbd4224ba6e02b748084c570d1fad9`
- Source tree: `e0bcfb2d510f0cb4d5e94dccb099911dcc487259`
- Branch: `codex/wsp-first-passage-20261229-c072`
- Runtime run: https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52659508174
- Exact-head job: `162964007935`; terminal **failure** on 2026-12-30 UTC.
- Prospective-merge job: `162964009986`, skipped for this push event.
- Documentary provenance run: `52659508189`, completed successfully.

## Actually executed checks

| Check | Observed result |
| --- | --- |
| Pinned source identity and toolchain | PASS |
| Local qualification guard regressions | PASS |
| Formatting | PASS |
| All-target checks, all features and no-default features | PASS in both modes |
| Clippy, all features and no-default features | PASS in both modes |
| Pinned nextest and integration test tools installation | PASS |
| All-features nextest | **3019 run, 3019 passed, 46 skipped** |
| Descriptor-relative file safety | PASS |
| Original ledger integrity suite | 29 tests, PASS |
| Original capture tamper suite | 9 tests, PASS |
| Original capture identity check | PASS |
| Current mapping/source projection check | **FAIL, exit 2** |
| No-default-features nextest | **SKIPPED** after mapping failure |
| Later Python/control-plane/release/external checks | **SKIPPED** after mapping failure |

The all-features nextest execution took 295.896 seconds after the compilation
stage. Its 3019 passed tests include the five First-Passage helper tests, all
thirteen `weight_guard::tests` tests, and all eleven `weight_guard_journal::tests`
tests. The new three-channel constraint, exact rejected-edit rollback, malformed
contract refusal, completed source mismatch, and interrupted journal recovery
therefore executed successfully in the real Runtime test binary in that mode.
This is stronger evidence than the earlier standalone five-helper qualification,
but it does not establish no-default execution or the complete release pipeline.

## Concrete failure

The existing, unchanged checker reported:

```text
stored ledger differs from current repository mapping/source projection
```

The selected file is
`docs/qualification/rea-original-discovery-20261225/LEDGER.json`. The WSP patch
changed mapped `src/mcp/mod.rs` and `src/mcp/server.rs` source bytes. The ledger
had not refreshed those source records or their aggregate manifest digest.
Refresh uses the repository's existing `assemble_ledger` and `write_json`
functions with the pinned immutable catalog snapshot and unchanged original
environment. No checker, original probe output, raw upstream pin, qualification,
or compatibility scope should change. The separate refresh receipt records the
exact before/after comparison and actual lightweight checks.

## Raw evidence

- `github_ci_terminal_raw.json`: decoded GitHub job log retained as JSON data,
  bound to source/run/job identities.
- `github_ci_terminal.log`: exact UTF-8 encoding of that decoded content,
  **780399 bytes**, SHA-256
  `c0a5431fceaca94a89f3e8793fe17b3fb3a62dc2df34a747fdaff4f6abdb308f`.
- `github_ci_terminal_status.json`: terminal run/job/step observations.
- `github_ci_terminal_summary.json`: actual nextest summary and all 29 focused
  helper/guard/journal PASS lines; produced by `summarize_runtime_ci.py`.

Earlier ROG sparse-input and OOM receipts remain preserved separately. This CI
run does not rewrite those attempts as successful. A new published commit must
have its own complete CI evidence after refreshing the ledger.
