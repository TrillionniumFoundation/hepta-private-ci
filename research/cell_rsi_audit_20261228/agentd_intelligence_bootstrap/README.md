# Explicit Agentd intelligence bootstrap

## Scope and source

This stage composes the existing Agentd intelligence runner, invocation provider,
product-policy host and shared-terminal owner as one explicit, failure-atomic
installation. The Rust baseline is commit
`e5015a496f2f9a67975d40cd446439ed45cc4730`, tree
`28f702573e913d65b9075daa180a4c0f6dc6ee8d`.

The public entry point is
`bootstrap_agentd_intelligence_v1(&mut AgentdConfig, AgentdIntelligenceBootstrapV1)`.
Deployment supplies its authority path and verifier, an already activated
`ActivatedLearningTrustV1`, actual invocation-provider Arc, policy pins, existing
learning-sink Arc, and existing shared-terminal bootstrap. This function does not
issue authority, activate a trust root, grant Replay, create an artifact lease,
invoke a provider, start an actor or change defaults.

## Installation contract

| Requirement | Enforcement |
| --- | --- |
| The caller retains its original configuration | The entry point borrows `&mut AgentdConfig`; failure does not consume it |
| Empty owner slots | The final crate-private installer checks runner, provider, policy and terminal slots before assignments |
| Agent, generation and Replay consumer identity | Existing policy and terminal identity checks precede installation |
| One exact learning owner | The existing `Arc::ptr_eq` check rejects distinct sinks with equal trust contents |
| Same evaluation, policy and ledger verifier | Policy uses the supplied activated verifier; the ledger verifier digest is checked again under its writer lock |
| Exact activated distribution | The ledger distribution digest must match the supplied activated distribution under the same lock |
| No partial installation | After all checks, four assignments have no intervening fallible operation |
| Failure and cancellation release | Rejected new dependencies drop; caller-held Arcs and pre-existing owners remain intact |

The existing distribution digest binds root metadata, distribution ID, generation,
effective time, signed issuance/expiry times and verifier contents. Equal verifier
digests alone are insufficient. This constructor checks a consistent installation
snapshot; it does not add automatic trust rotation or a deployment-refresh service.

Final checks and installation share one learning-writer critical section. The
nested `terminal.require_policy_host -> host.require_learning_sink` chain only
compares Arc identity; it does not acquire the writer mutex again.

## Validation

| Attempt | Command | Actual result | Recorded wall seconds |
| --- | --- | --- | --- |
| test_1 | `just test -p codex-hepta-agentd` | Summary [  38.533s] 338 tests run: 332 passed, 6 failed, 6 skipped | 361.057491 |
| test_2 | `just test -p codex-hepta-agentd` | Summary [  49.711s] 339 tests run: 339 passed, 6 skipped | 412.135286 |
| fix | `just fix -p codex-hepta-agentd` | exit 0 | 186.958550 |
| fmt | `just fmt` | exit 0 | 0.348318 |
| scope_fmt | `just fmt` | exit 0 | 0.220033 |

The final five source files are byte-identical to the successful test_2 input; fix/fmt made no changes to those five files. The standard tool made two automatic fixes in an unrelated baseline file; that complete automatic edit and its diff are retained in quality_1 and the exact baseline bytes were restored. See QUALITY_SCOPE_RESTORATION.json. All seven protected admission files remain byte-identical to the baseline.


Eight new tests reuse the existing signed qualification fixture and temporary real
Fleet, Memory, ledger and independent witness owners. The provider probe returns
an error if invoked: it does not fake a successful production invocation.

Coverage includes existing signed runner preparation, exact Arc owner identity,
agent/generation mismatch, policy/trust mismatch, late constructor failure with
unchanged config, duplicate installation preserving old owners, cancelled waiting
requests followed by config drop and writer release, and an activated alternate
distribution with unchanged verifier contents that must be rejected. Checks also
confirm no provider invocation and no bootstrap learning-record append.

The original failed attempt remains in `attempt_1_frozen/` and `test_1/`.
Four failures came from the new test setup opening a source-agent Memory directory
without first registering its Fleet manifest, so Fleet reopening returned an
unrelated `NotFound`. Two assertions expected internal detail although the
established Display contract returns the stable `agentd.intuition.invalid_host`
code. The next version registers that source agent and asserts the stable code.
It also implements the separately required borrowed-config atomic installation
and exact activated distribution binding. The failed attempt is not relabelled.

The scoped command is `just test -p codex-hepta-agentd`, followed by the required
`just fix -p codex-hepta-agentd` and `just fmt`. Commands run from `codex-rs`
with pinned Rust/Cargo 1.96.0, Just 1.58.0, four build jobs, offline Cargo resolution
and the authorized task target cache. The existing nextest retry/skip/profile
settings are unchanged; there is no RUSTFLAGS, feature or debug-profile override.
An initial version probe from the repository root reported the host default
1.100.0; the later `codex-rs` probe confirms the pinned 1.96.0 used for these
commands. Both observations are retained. Command receipts record measured wall
time; they do not claim to measure all discovery or review time.

## Remaining integration boundary

The actual e501 provider interface is
`build(&AgentdIdentity, &RunStartRecordV1) -> Result<AgentdIntelligenceInvocationV1, AgentdError>`.
Its invocation has `request`, `inputs` and optional `intuition_product`.
This patch accepts that host-supplied interface.

Research commit `f564ad396e3142fa306b6a40305c6c24b33f539d` instead contains
`intelligence_run_binding.rs` (Git blob
`fb402a26eca7557f9efed26dee620759c116c761`) with `AgentdCommittedRunV1`,
typed cell/evaluator ports and `OpenRun` / `OpenPublishedRun` closures.
Those types and provider methods are absent from the complete e501 Agentd tree;
`INTERFACE_REVIEW.json` retains the exact scoped search. They have not been
introduced or described as mainline functionality here.

A future port must bring the typed cell, objective-material, selected-evaluator,
RunPorts and lifecycle/config changes together, then bind actual deployment
providers and authorities. HeptaRuntime HIA acquire/invoke/release leases do not
already implement this provider and are not converted into it here. The upstream
opt-in `ResearchJointPortfolioV1` export and implementation remain unchanged.

This stage closes explicit owner composition and failure lifecycle. It does not
claim an ordinary CLI deployment, migrated research RunOpen lifecycle, complete
native training or general recursive self-improvement.

## Evidence and reproduction

`PUBLIC_FILES.json` lists the five delivered Rust files and evidence with exact
byte counts, SHA256 and Git blob identities. `PUBLIC_MANIFEST.json` binds evidence
to original receipts and frozen sources. Public logs replace only the observed
operator-home prefix with `<operator-home>/`; both original and projected sizes
and hashes are recorded. Gzip is lossless over the projected bytes. No projection
is assigned an original file's different hash; original raw receipts remain in
the private task directory.

Materialize the fixed baseline plus the five delivered Rust blobs, then run the
scoped commands above. `FINAL_VERIFICATION.json` records the seven unchanged
protected admission files and the final exact diff. Historical failed sources
are evidence, not source to install. Blob publication does not move a Git ref.
