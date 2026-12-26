# learning.plasticity developer quickstart

This guide covers source development and repository qualification. Plasticity
generates and durably records next-snapshot proposals. Selection, installation,
topology application, acceptance, activation, promotion and release remain owned
by their external authorities. The long-lived Agentd runtime owns the mutable
proposal stores; a proposal handle does not contain a writer or trust root.

## 1. Read the current boundaries

Read [TECHNICAL.md](TECHNICAL.md),
[CURRENT_IMPLEMENTATION.md](CURRENT_IMPLEMENTATION.md),
[OPERATIONS.md](OPERATIONS.md) and
[IMPLEMENTATION_MAP.json](IMPLEMENTATION_MAP.json) before constructing requests.
The map and generated status describe source capabilities. They do not establish
that a target host, an exact CI candidate or an independent acceptance authority
has completed qualification.

The current frozen-iteration implementation is in
`codex-rs/hepta-agentd/src/self_iteration.rs`. Its explicit public submission
methods are `PlasticityRuntimeHandleV1::propose_self_iteration_parameter` and
`propose_self_iteration_topology`. They require the existing runtime owner to be
configured with a terminal journal. This API and its repository tests do not
prove that every production control-engineering caller supplies an
`IterationEnvelopeV1`. Keep that deployment-composition obligation separate from
the ordinary state-held parameter/topology producer.

## 2. Freeze and account for a parameter proposal

Start with a validated `IterationEnvelopeV1` and freeze the exact base commit and
tree, objective, grammar digest, selected artifact, proposal window, baseline and
exact-successor generation. Freeze the complete learnable parameter inventory,
typed mutation policy, deterministic scales and signals, current artifact/ledger
and owner-evidence frontiers, and the independent Generator, Observer and
Evaluator evidence before submission.

The current root exports of `codex_hepta_plasticity` use `generator_v3` coverage.
Pass concrete expected parameter IDs and evidence-bearing gaps; a caller-supplied
set digest and count are not the current API. In an already prepared request,
the construction sequence is:

```rust,ignore
let generated = generate_parameter_candidates_v3(profile.clone())?;
let coverage = build_generator_coverage_receipt_v1(
    &profile,
    &generated,
    expected_parameter_ids,
    explained_gaps,
    owner_frontier_digest,
)?;
verify_generator_coverage_receipt_v1(&profile, &generated, &coverage)?;
```

This is a schematic fragment, not a complete signer or executable fixture. The
profile contains the `ParameterMutationPolicyV1` bound to the envelope grammar,
artifact and window. Every learnable policy parameter must appear in the expected
inventory. Each expected parameter must be an actual signal or a
`GeneratorCoverageGapV1` with a nonzero evidence digest and a typed reason.
Duplicate IDs, an omitted learnable parameter, an unexplained gap, a changed
generated set or a changed receipt are rejected. Completeness is relative to
this declared bounded profile, not all useful updates in a model's search space.

| Current terminal | Meaning and required treatment |
| --- | --- |
| `UpdateCandidates` | The bounded generator produced an admissible update candidate. |
| `ZeroEligibleSignals` | No signal entered the profile; account for the complete inventory with explicit gaps. |
| `PolicyDisabledUpdates` | Signals exist but the scale policy contains no enabled update scale. |
| `NoAdmissibleUpdate` | The search considered signals and scales but produced no admissible update. |

The three no-update terminals remain distinct. They cannot carry an update, and
the current authenticated product requires the exact no-change attestation.
Never relabel a missing inventory or invalid evidence as a successful no-update
result. The separate public `coverage_v1` compatibility module is not the
`generator_v3` receipt consumed by this product path; an old `Incomplete`
disposition is not an admissible substitute.

Populate the current `ParameterPlasticityProductRequestV1`, including its
coverage and matching signed coverage attestation. Derive `request.proposal_id`
with `parameter_iteration_proposal_id_v1(&envelope, &coverage, &request)` from the
complete frozen request. Despite its API suffix, this helper uses the V2 digest
domain and binds the signed admission frontiers. An old digest is not silently
accepted as the same replay identity. Put those exact values into
`SelfIterationParameterSubmissionV1`, with an absolute deadline no later than the
envelope expiry, and submit through the existing runtime handle.

`validate_self_iteration_parameter_bindings_v1` verifies that outer coverage and
attestation equal the product fields, that envelope/coverage/policy grammar
digests match, and that artifact, window, owner frontier, generator digest,
successor generation and derived proposal ID agree. The runtime then performs
current authentication and owner checks; a successful data-only validator or
receipt-construction helper is not a durable acknowledgement.

## 3. Submit topology and interpret acknowledgements

Topology starts with the no-change candidate and bounded typed structural
operations. Each update retains capability, compatibility, lesion/ablation,
resource, security, migration, rollback, writer-handoff and evidence bindings.
The authenticated product verifies independent roles and a typed
`WriterHandoffPlanV1`; no proposal grants topology-apply authority.

Derive the current topology identity with
`topology_iteration_proposal_id_v1(&envelope, &request)` and place it in the
request before creating `SelfIterationTopologySubmissionV1`. This identity also
uses the V2 domain, including current signed admission and generation payloads.
Use `PlasticityRuntimeHandleV1::propose_self_iteration_topology` on the same
explicitly configured owner, rather than creating a second writer.

Successful parameter and topology results contain the corresponding
`SelfIterationParameterReceiptV1` or `SelfIterationTopologyReceiptV1`. Bind the
envelope and proposal identity, product-composition digest, original registry
sequence/frame and committed-anchor frame. For parameters, also bind the
coverage receipt and distinct terminal. The runtime returns success only after
the real authenticated product and anchored store operation, receipt validation,
and terminal-journal append/synchronization. A public receipt struct alone does
not prove those operations occurred.

An identical retry is still checked against current authority and exact semantic
bindings. A retained terminal does not permit stale trust or a changed request.
Cancellation or loss of the response after enqueue is explicitly uncertain:
product effects may exist even when no terminal was returned. Reconcile the
original store and independently retained anchor before deciding whether retry
is permitted.

A later live canary additionally requires the authenticated observation chain and
the external runtime owner's separate FinalUse grants. Healthy replacement and
stopped/quarantined recovery remain distinct operations.

## 4. Verify the current source

From the repository root, run the restored contract and reporter regressions:

```bash
python3 -m unittest -v scripts.test_learning_plasticity_contract \
  scripts.test_learning_plasticity_status
```

Run Rust commands from `codex-rs` using the repository runner:

```bash
just fmt
just test --locked -p codex-hepta-plasticity
just test --locked -p codex-hepta-intelligence
just test --locked -p codex-hepta-agentd
```

Inspect actual passes, failures and skips. Formatting modifies source; retain and
commit reviewed changes before collecting clean-source execution records. Do not
clear index flags or substitute a staged tree for the recorded tested commit.
For CI owner selection and strict lint, use the existing
`scripts/hepta_ci_dependencies.py` planner with the exact base and tested commits,
its `--action test`, `--action fmt` or `--action clippy`, and an external
`--record-output` path. The planner retains reverse consumers, `--all-targets`
and `-D warnings`. Its current feature selection is not the retired workflow's
blanket `--all-features`; run additional feature qualifications only for an
explicit applicable obligation.

Then run the existing document checks from the repository root:

```bash
python3 scripts/hepta-module-docs.py refresh-derived --check
python3 scripts/hepta-docs.py verify --profile development
```

`blocking-ci` retains automatic pull-request/main selection, its four native
shards and strict fan-in. The consolidated qualification workflow retains its
existing source-head/base-merge matrix when called for a pull request; deep
qualifications remain reusable or manually requested. The module contract and
status observations are attached to those existing steps. An unaffected owner,
a skipped native shard or a docs-only route does not establish the old broad
all-feature/deep-qualification coverage. `CI required`, `Architecture required`,
process qualification, Lane F and the live-runtime canary remain independent
obligations.

### Refresh mapped source identities through reviewed changes

Use a complete, clean checkout of the source being observed. The existing
migration command rejects hidden index entries and dirty tracked source; do not
clear those protections or substitute an uncommitted staged tree. Record that
checkout's actual commit and tree before running the original module-scoped
commands:

```bash
python3 scripts/hepta-implementation-maps.py migrate \
  --module learning.plasticity --module runtime.agentd
python3 scripts/hepta-implementation-maps.py sync-plasticity-status
git diff --binary --full-index -- \
  docs/modules/learning.plasticity docs/modules/runtime.agentd
```

Retain the original command output and review the resulting map/status diff
before committing it. In exact-blob mode, `sourceBase` remains integration
provenance; `sourceBlob`, `sourceObjects` and `observedAtHead` describe a separate
source observation. A historical observation is not renewed by a test edit or by
copying one new hash into a map. Verify the reviewed result with the existing
document checks and collect execution records only for their actual source.

The historical branch-specific source-rebind workflow committed and pushed these
changes with a bot credential. The current publication route uses reviewed
commits and retains read-only CI credentials. It does not reproduce that
automatic writer or the old convergence workflow's automatic patch/archive job.
These are explicit workflow-policy differences, not evidence that either job
executed or that migration succeeded. The module-scoped migration and review
procedure above preserves the source-maintenance operation; package, Lane F and
target-host qualification still require their own actual results.

## 5. Recover without manufacturing an acknowledgement

The current process descriptor explicitly chooses `bootstrap_new` or `reopen`,
an absolute private journal path, nonzero scope and writer fence, and a bounded
record count. Bootstrap never overwrites an existing journal; reopen never
creates a missing one. Scope, fence and capacity must match the stored header.
The current HPTITE02 journal rejects old HPTSIT01 and HPTITR01 files without
conversion or truncation; historical HPTITF01 frames are not a current replay
format. A process-generation change does not authorize a new journal fence.

The Unix opener uses mode 0600 for creation and checks the same opened regular
file, single link, canonical parent and separation from other bootstrap inputs.
That creation mode is not a claim that reopening revalidates an owner/DACL
policy. Keep enrolled parent directories stable for its lifetime; this opener is not a retained
ancestor-handle API. Unsupported platforms retain their explicit rejection.
Only a valid incomplete final frame may be repaired. Complete corrupt frames,
invalid prefixes and acknowledged-history loss must remain available for
operator reconciliation.

The following registered tests cover distinct parts of this path. Run them
through the complete applicable package above or the repository runner's
documented selection mechanism; names here are source references, not results.

| Source file | Recovery or binding oracle |
| --- | --- |
| `control_engineering_terminal_journal_tests.rs` | `protected_journal_reopens_replays_and_preserves_chain`; `complete_frame_mutation_corpus_fails_closed` |
| `plasticity_process_iteration_tests.rs` | `exact_modes_preserve_existing_bytes_and_never_fallback_to_creation`; `original_hptsit01_header_is_rejected_without_conversion_or_truncation` |
| `plasticity_runtime_iteration_tests.rs` | `both_kinds_return_only_after_product_anchor_and_reopenable_terminal`; `real_anchor_failure_after_registry_write_reports_uncertain_product_outcome`; `actual_terminal_write_failure_after_product_never_returns_success` |
| `plasticity_runtime_budget_tests.rs` | `aborted_waiter_keeps_budgets_and_process_lease_until_work_finishes` |
| `plasticity_runtime_clock_tests.rs` | `current_owner_evidence_expiry_is_not_frozen_at_enqueue`; `cancellation_during_service_validation_prevents_both_appends` |
| `generator_v3.rs` | `coverage_rejects_silent_parameter_omission_and_unexplained_gap`; `coverage_distinguishes_empty_signal_empty_scale_and_filtered_search` |

Retain the underlying parameter/topology anchored-reopen, real Agentd lifetime
and live-runtime fault/recovery qualifications described in OPERATIONS. A
terminal-journal test does not substitute for those product-store or target-host
tests. Never invent an external anchor from a suspect registry, advance a fence
to skip an interrupted generation, or retry a poisoned writer in place.

## 6. Handle failures at the actual boundary

| Current failure or condition | Required action |
| --- | --- |
| `MissingCoverageGap`, `CoverageGapEvidenceMissing` or other coverage rejection | Freeze submission and restore the complete concrete inventory and current owner/policy evidence. An omission is not a no-update terminal. |
| `ProposalIdentity` or frozen-binding mismatch | Rebuild from the exact envelope, current signed frontiers and current digest domain; do not rewrite a retained receipt. |
| `InvalidDeadline`, `Expired` or `DeadlineExceeded` | Establish a new valid bounded attempt from fresh evidence. A deadline cannot extend envelope expiry; equality at expiry is rejected. |
| `RequestTooLarge`, `WorkBudgetExceeded` or `CandidateBudgetExceeded` | Reduce the declared request/profile or use an explicitly valid owner configuration. Do not bypass shared byte/work reservations or queues. |
| `JournalUnavailable` or journal preflight rejection | Configure/reconcile the exact journal before submission; no self-iteration product work is acknowledged on this path. Ordinary non-iteration submissions retain their existing behavior. |
| Product/finalization/journal outcome unknown, `CancelledAfterEnqueue` or `ResponseLostAfterEnqueue` | Treat effects as possibly written and reconcile. Missing response/terminal is not proof that nothing happened. |
| `OwnerPoisoned`, `Poisoned`, anchor persistence failure or indeterminate append | Stop new submissions, retain original bytes and external anchor/fence evidence, and follow anchored operator recovery. |
| `AcknowledgedHistoryMissing`, scope/fence mismatch or owner/frontier drift | Stop; preserve the discrepancy and re-establish current authenticated context before any separately authorized retry. |

Limits are the current owner's validated `PlasticityRuntimeLimitsV1`: separate
bounded queues with shared in-flight accounted-byte/work budgets. These charges
are not a peak-memory guarantee. Absolute and monotonic admission deadlines and
the current service clock are checked again before product work. After enqueue,
cancellation has the explicit uncertain outcome above; do not assume the retired
per-request timeout policy or a cancellation-induced rollback.

## 7. Produce an expiring exact-source observation

Use `hepta_ci_exec.py` records and their associated original logs. Plain log
presence, a compiler message or a single successful shard cannot establish a
module qualification. Keep output outside the source checkout, and set the exact
`SOURCE_SHA`, `TESTED_SHA`, `BASE_SHA` and `HEPTA_CI_LANE` for the command. A
`base-merge` record must describe the actual deterministic merge with the exact
base/source parents; do not label a source checkout as that lane.

```bash
PLASTICITY_EVIDENCE_DIR=$(mktemp -d)
export PYTHONDONTWRITEBYTECODE=1
python3 scripts/hepta_ci_exec.py \
  --output "$PLASTICITY_EVIDENCE_DIR/contract.json" --minimum-tests 6 -- \
  python3 -m unittest -v scripts.test_learning_plasticity_contract
python3 scripts/hepta-learning-plasticity-status.py \
  --output "$PLASTICITY_EVIDENCE_DIR/status.json" \
  --ttl-hours 24 \
  --receipt contract="$PLASTICITY_EVIDENCE_DIR/contract.json"
```

Supply those four identity environment variables from the verified checkout/CI
context before running this example. It deliberately does not choose a base or
manufacture a synthetic merge. Preserve the exact command record and its log
beside the observation artifact.

The module artifact binds the current tested commit/tree, source/base/lane,
implementation-map and OPERATIONS digests, workflow/run identity, bounded command
records and observation/expiry times. Missing, queued, running, rejected, failed,
timed-out, stale or identity-mismatched records remain non-success. Expiry bounds
the observation's freshness; it does not extend any source admission deadline.
Only the explicitly listed commands are observed. Required-workflow completion,
module qualification, target-host execution, physical rollback independence,
independent acceptance, activation and release are not granted by this reporter.

The reporter returns 0 only when every explicitly listed command observation is
verified as passed; 1 writes a missing, incomplete or failed observation; 2 means
invalid input or an unwritable output. The existing CI command steps remain the
qualification gates. Their companion artifact step accepts 0 or 1 so a legitimate
empty shard can retain `not_observed` without becoming a fabricated test pass;
it does not change any original command's failure or the strict fan-in result.
An output-generation failure remains an error. Artifacts expire at the earliest
included record's finish time plus the selected TTL, not a newly renewed lifetime
when the same records are reported again.

## 8. Retain the target-host qualification obligations

A target host requires evidence for one frozen source that `CI required` and
`Architecture required` succeeded; exact-source and deterministic synthetic-merge
compilation, tests and strict lint passed; Agentd process and Lane F qualification
completed; and the live topology cutover, forced fault and independently
authorized recovery canary passed. Feature-specific or platform obligations must
be named with their actual commands and results, not inferred from default-feature
package success.

Also retain proof of physically independent registry/anchor rollback domains,
file and parent-directory durability fault tests on the selected filesystem,
queue/verification/append/anchor timing telemetry, an operator recovery drill and
independent semantic/security review. Only the external acceptance and deployment
authorities may change acceptance, activation or release state. Repository source
coverage and the status artifact leave those decisions open.
