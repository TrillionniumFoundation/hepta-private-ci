# Circuit reconciliation on current main

The integration combines main `494689d10dde0883f9140b9ed6c42f1c97833fac`
(tree `33e293f02f9cceb339ffeb8aea77832d1cd924f5`) with the existing
claimed-activation reconciliation from PR 7992,
`02e2c3d33c911f63302d46a8228b8f53a30252c2`. Main's newer terminal completion
replay is preserved. The recovery implementation and its two original test
modules are unchanged from that candidate; this is integration qualification,
not a claim that the earlier implementation was newly invented here.

Reconciliation changes the expired run fence while retaining the same claimed
activation, input and original claim timestamp. It never makes unknown work
ready or dispatches it again. Initial and recovery leases stop at Fleet expiry.
The new composition regression exercises all four terminal roles, owner/fence
replacement, database reopen, exact replay at and after both lease expiries,
old-fence rejection, conflicting-output rejection and unchanged durable state.

The independent native source archive's complete Git tree was recomputed and
matched the pinned main tree before the seven-file overlay. The local baseline
commit `78eadd7b331b5c663dde786dc57ef928d22f79fc` is a snapshot for the original
formatter, not a claim to have reconstructed main's Git history. Tests used the
original Rust 1.96 workspace, Cargo.lock and `just test` recipe.

| Native step | Result | Runner elapsed |
|---|---|---:|
| Initial runner mistakenly selected Rust 1.95 | Refused before compilation, exit 101 | 2.937 s |
| First correct-toolchain package test | 126 passed, one precise old error expectation failed | 932.933 s |
| Package test after assertion correction and new regression | 128 passed, zero failed/skipped | 120.443 s |
| `just fix -p codex-hepta-automation --offline` | Exit zero, no source changes | 340.259 s |
| `just fmt --base HEAD` | Exit zero, no source changes | 1.669 s |

The first real test failure exposed an outdated assertion after lease capping: the run-lease
gate now returns `StaleFence` at Fleet expiry before the old Fleet gate could
return `Invalid`. The correction requires exact `StaleFence` and additionally
asserts the stored capped expiry. It does not weaken the test to any error.
Both failures remain in the evidence. Final test execution itself took
40.209 seconds; runner timing includes compilation and post-command hashing.

The final command was `just test -p codex-hepta-automation --locked --offline
--test-threads 2`. All 11,579 source entries were unchanged across that test,
fix and format. No tests were rerun after fix/format, as AGENTS.md instructs;
the final source is nevertheless byte-identical to the passing test input.
`git diff --check` also passed. Processes used a one-CPU quota, a 4 GiB memory
cap and a 30-minute outer deadline; no GPU was used. Clippy retained existing
warnings in unchanged Automation and third-party code.

`summary.json` indexes source hashes and all native command receipts.
`native_evidence.tar.xz` retains full stdout/stderr, before-command source
inventories, input packets and the original runners. Only gzip manifests were
expanded for archive compression; `evidence_index.json` contains original and
expanded hashes. The archive SHA256 is
`af9b885c3be6f53dc071a8bdd90e290f1dbdd53a4746242eb4de4359022f2de4`.

This does not authenticate an external computation's original dispatch owner.
The host must persist the original request/owner binding before dispatch and
verify retained results. Recovery still needs a live Fleet lease. Learned
topology, model quality, useful-work eligibility and late-Fleet renewal remain
separate gates. No Bazel, whole-workspace or deployed-head test is claimed.
