# Group System2 / NDU boundary

The NDU crate provides deterministic, advisory Group System2 decisions for a
population of Neuron Cells. These decisions do not authenticate a caller or
grant permission to execute.

## What is fixed

- `GroupNduSubjectV1` binds the group owner to a subject class (`Domain` or
  `Agent`), group identity, generation, objective, shared encoder artifact and
  utility profile.
- `GroupCellObservationV1` carries each Cell's head/action evidence and a
  bounded resource cost.
- `GroupDecisionTraceV1` binds the input, route, behavior, terminal outcome,
  complete candidate-set digest, and every Cell observation.
- `decide_group_continuation_v1` requires one legal explicit abstain candidate,
  rejects duplicate candidate IDs and duplicate Cell observations, rejects
  negative cost/risk/uncertainty, verifies subject/generation bindings,
  enforces Cell and candidate caps and bounded ASCII identifiers. It chooses a
  legal continuation only when its net value is strictly positive, strictly
  exceeds the legal abstain candidate's net value, and the trace has remaining
  budget. Cell cost at the resource ceiling leaves no continuation budget;
  cost beyond that ceiling rejects.
- The result always carries `AuthorityPosture::DENY_ALL`. It cannot authorize
  model invocation, selection, promotion, release, external effects, or
  durable mutation.

## What this does not claim

This is not a learned FBSDE, a trained critic, a hidden-chain-of-thought
implementation, or evidence that System2 reasoning has emerged. The current
policy is a replayable continuation gate:

net = continuation_value - current_value - cost - risk

The candidate set is digest-bound and the trace digest is deterministic, so a
future learned critic, Neural Differential Utility solver, or router can be
introduced behind the same owner boundary and compared against this baseline.

The neuron crate provides diagnostic `CellEvidenceV1` from a `CellHeadOutputV1`
and a local runtime receipt. The adapter now lives in
`codex_hepta_intelligence::group_cell_observation_from_evidence_v1`
(`hepta-intelligence/src/neuron_observation.rs`), keeping Neuron composition
out of the NDU crate's dependency graph. It widens Q24 value and uncertainty to
Q32 with checked arithmetic and derives cost from checked execution time plus
queue age. It rejects zero evidence/head/action digests, negative uncertainty,
and arithmetic overflow. The adapter supplies a deterministic observation; it
does not authenticate the public evidence object or authorize continuation.

The owner-bound continuation entry additionally binds the complete subject
identity into the trace. `preflight_bound_group_future_cost_v1` recomputes and
checks that bound decision and returns a `GroupBudgetPreflightV1` cost quote. A quote is neither a resource
reservation nor an execution grant; an abstain decision has a zero quote.

## Shadow depth controller

`NDU_SHADOW_SYSTEM2.md` and `shadow_system2.rs` add the next owner-local seam:
`NduShadowRequestV1` binds the input, stem, shared Encoder, group adapter,
critic, trajectory, and policy digests. The pure fixture controller can hold,
spend one bounded depth step, or abstain when depth, budget, risk, or
uncertainty fences require it. The result carries replayable request and receipt
digests and remains `AuthorityPosture::DENY_ALL`.

This fixture is not a learned critic and does not mutate runtime state. The
future learned critic and adaptive-depth model should be trained offline and
promoted only after it beats this deterministic baseline on replayable utility,
risk, resource, abstention, calibration, and OOD slices.
