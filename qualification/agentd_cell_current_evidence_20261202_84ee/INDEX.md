# Actual Agentd host consumes current Cell evidence

The opt-in bootstrap transfers a concrete Cell owner into the real `runtime::run`.
`RuntimeTasks` owns its lifetime; queries retain fixed scope, full host identity,
generation/readiness checks, bounded queuing and the original fresh witness check.
Shared journal-frame and partition numerical-checkpoint identities stay separate.
No standalone descriptor loader, trajectory producer, training writer or reward right is added.

## Frozen native qualification

Tested source: `84f3e4eba54ebab638a38d994242aa46b95adbf6`, Rust 1.96.0, original local nextest profile.
Focused: 1 passed (4.598 s); full Agentd: 280 passed, 6 existing skips, 0 flaky (89.501 s).
All 10,884 captured inputs stayed unchanged through both gates.
The same-source CLI/host were rebuilt and their SHA-256 checked before each gate.
Required Bazel lock maintenance and unit-target query passed; Bazel tests were not executed locally.
Final scoped fix/format and diff check passed. The separate evidence records the exact final source diff.
No tests ran after fix or formatting. Original setup, fixture and transport failures remain retained.

[Exact evidence and directly reviewable scripts](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/audit/agentd-cell-host-native-20261202-84ee/qualification/agentd_cell_current_evidence_20261202_84ee).
This is a stacked candidate, not a merge to main or an online-learning qualification.
