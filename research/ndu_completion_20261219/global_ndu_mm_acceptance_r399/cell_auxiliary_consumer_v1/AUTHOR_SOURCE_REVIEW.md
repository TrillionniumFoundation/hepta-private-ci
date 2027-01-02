# Cell declared auxiliary policy — author source review

## Outcome

The patch closes an actual consumer gap at the existing Cell decision boundary.
A sealed, one-context declaration changes the winner used by decide_cell, and
the existing state owner commits that winner with the original checkpoint and
cost fields. Its version, full input and both value bounds enter the existing
semantic-request/journal identities. It is not merely an unused score helper.

Status is SOURCE_ONLY. Static source and identity reasoning have been completed;
compilation, five new tests and normal FIX/FMT remain unrun. No physical
global-NDU controller or paid-cost admission is claimed.

## Reviewed chain and original semantics

The complete fixed cell_kernel, cell_role, cell_binding, cell.rs, cell_types,
cell_owner and cell_journal source was read. The original prepare path validates
definition, scope, frontier, deadline, exact mask and encoder output. The original
inference module retains admission before dispatch and uses readback to resolve
pending work. The original journal's live commit and cold decoder both call
cell_journal_transition::validate_commit. Receipt framing is untouched.

The original selector initializes best=0 and chooses a legal positive activation,
otherwise Abstain. That remains the exact default branch. Auxiliary lower bounds
can all be negative, so the new policy uses Option<(index, i64)> and compares every
legal declared value including Abstain; no sign-based zero cutoff is reused.

Original role binding hashes the base definition and a role seal. The new hash
composition is base -> optional role -> optional auxiliary, with exact prior-hash
checks at each boundary. Existing no-auxiliary bytes therefore remain unchanged.
Role-after-auxiliary and a second auxiliary binding are rejected. The existing
role observation/metrics methods are widened to any kernel carrying the same
sealed role; they still join the original committed receipt and deny proposal-only
evidence. The new role regression exercises that generic path.

## Context and mutation argument

Binding retains a fresh immutable seal, behind Arc, holding an owned input copy
and owned declaration. Its public API exposes only a shared declaration reference.
The original public CellDefinition fields remain guarded by recomputed base
identity, so mutating candidates, model/runtime budgets or bundle after binding
does not silently change the frozen policy.

The hash commits the old definition, original semantic input, checkpoint-before,
continuation/payoff contract, center/rate and every lower/upper pair. Candidate
identities and order already belong to the original definition. The stored new
semantic request uses the resulting new definition digest. Full input equality
and checkpoint equality are checked before the encoder. Upper-only edits are
identity-relevant even though selection reads only lower bounds.

This is one frozen context, not an in-place upgrade of a running owner. Owner
admission additionally checks its scope/frontier against the seal. Existing
revision/epoch/model admission/commit conflict and original request deduplication
remain unchanged.

## Durable correctness and fallback

The new durable check is in the already-shared append/replay transition
function. Existing checkpoint, one-hot/mask, source, clock and deadline checks
still run. The new branch joins the sealed request/operation/scope/frontier,
checkpoint-before, objective/model/time, deadline and exact original mask.
It recomputes the same calibration result, applies the same six resource/deadline
conditions, then checks the selected candidate. A forced fallback cannot be
turned into an auxiliary action. The old in-memory owner still receives a
private proposal from decide_cell and applies its existing settle_at rule.

One test now submits the forged receipt through the actual journal commit API
rather than calling only the pure helper. Journal/witness/pending snapshots are
compared around that failure, and the unmodified proposal then commits. A
separate test covers pending cold recovery and a missed deadline without another
feature execution.

The receipt wire has no new table field. Recovery needs the original frozen
definition supplied by the host; the journal header identifies it. No report
claims that the old receipt alone contains the full declaration.

## Arithmetic, cost and physical scope

Only signed i64 comparisons are new in selection. Input values and parameters
are exact Q32 declarations; the consumer does not compute approximate moments,
roots, scores, or the upstream error envelope. The comparison is bounded by
the original 256-candidate limit. Original calibration is reused and checked
again in durable validation, without a neural forward.

Model latency, queue age, resident/transient bytes, checkpoint bytes and
consumed/truncated input remain the original fields. They are not paid net
terminal costs. No AuthBus amount is synthesized, no missing cost becomes zero,
and no unclassified scalar is relabeled. A true interval or NDU improvement
requires the external declared/physical prerequisites described in API_AND_SCOPE.

There is no Cargo dependency change: hepta-ndu already depends on hepta-neuron,
and this patch does not create the reverse dependency. No HIA text, opcodes,
ABI, artifact identity or feature default changes.

## Source review coverage

Full new modules and modified production sources were reviewed; the existing
cell_journal_tests.rs was reviewed only at the new hook and the support ranges
listed below. Full supporting original reads: AGENTS.md, justfile, neuron Cargo.toml, ndu
Cargo.toml, neuron BUILD.bazel, cell_types.rs, cell_test_support.rs,
cell_inference.rs, cell_owner.rs, cell_journal.rs and cell_journal_codec.rs,
plus the complete modified production preimages.

Partial supporting reads (full bytes retained, no expanded acceptance):
- cell_journal_tests.rs: 1-240 and function index, plus the unchanged two-line
  module insertion context. Its other existing tests were not re-audited.
- cell_role_journal_tests.rs: 1-210, including the existing pub(super) describe
  helper used by the new test.
- runtime_types.rs: 608-656, both calibration feature branches.
- cell_inference_tests.rs: prior 1-180, plus 170-335 for recovery semantics.

All support is pinned to the same 1dcf16b1... source. The prior broader audit
f26a2c2d88f5eb14a4ca6aec361a924b13d3f7c0 remains the source for the current
encoder/output/cost/HIA gap analysis; it is not recounted as new actual testing.

## Next gate and residual risks

The concrete remaining verification is normal Rust compilation and the five
defined owner tests under the fixed source. The source-only review cannot
substitute for that gate. No compiler or formatter was run here, so the final
normal formatter may change layout. The peer should focus on generic role
method compatibility, wrapper encoder/checkpoint projection, actual journal
failure atomicity and exact late-cost equality.

A producer capable of giving this table from the current model's joint terminal
law, physical fees and admitted encoder/history remains absent. This patch
makes its future data affect the real selection path once explicitly supplied;
it does not silently enable that producer or solve its scientific premises.
