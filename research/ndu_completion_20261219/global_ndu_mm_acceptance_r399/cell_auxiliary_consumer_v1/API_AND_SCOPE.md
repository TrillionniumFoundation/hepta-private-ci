# Cell declared auxiliary consumer — SOURCE_ONLY contract

## Concrete behavior

This patch adds an opt-in, version-bound decision policy to the existing
`codex-hepta-neuron` Cell pipeline. The ordinary host still calls
`prepare_cell_step / infer_cell / decide_cell / commit_cell_step`, or the
corresponding retry-aware entry/readback. No new solver, inference provider,
work queue, native binary, model or physical-effect path is added.

The existing activation policy remains the default. A host can bind a
`CellDeclaredAuxiliaryV1` to a definition using
`bind_declared_auxiliary`. The resulting sealed
`CellAuxiliaryKernelV1<K>` delegates the original state kernel, checkpoint
type, validation and calibration. The existing `decide_cell` consumes the
bound auxiliary table when calibration and resource/deadline gates allow.

The new policy selects the legal candidate with maximal signed lower bound.
Ties follow the original candidate order. Abstain is a real candidate with a
declared interval; it is neither omitted nor assigned an invented zero. If
calibration/resources/deadline force Abstain, the original fallback wins.
Late settlement still preserves the original compute-cost fields.

## Declared objective and exact representation

The only profile in this version is the fixed global-terminal quadratic
auxiliary objective

```text
Q(a; m, rate, pi_c) =
  E_declared[(1 + 2 * rate * m) * Y - rate * Y^2 | context, first action a,
             then the frozen continuation policy pi_c].
```

The action-independent additive constant is omitted. This is the fixed
auxiliary subproblem of the existing precommitment representation, not
conditional NDU re-optimization at each observed history.

- `center_q32: i64` is exactly m * 2^32.
- `rate_q32: u64` is exactly rate * 2^32 and must be nonzero.
- Each `lower_q32 / upper_q32: i64` is an exact signed Q32 interval.
- The producer must outward-round its values to this representation. The
  consumer performs no floating conversion, saturation, or approximate
  comparison. Values outside the representation require producer refusal.
- `input.objective_digest` names the original global objective.
- `input.ndu_snapshot_digest` names the declared model snapshot.
- `continuation_policy_digest` names the same fixed continuation policy for
  all rows.
- `payoff_contract_digest` names termination, terminal units and the declared
  cost interpretation.

The API checks structure and immutable identity. It does not prove that a
digest resolves to an honest model, that any interval contains a physical
expectation, that costs have settled, or that all real outcomes are covered.
There is deliberately no `verified=true`, no `paid_cost=0` default and no
upgrade of `UnclassifiedObservedScalar`.

If all supplied intervals are valid for the same declared problem, then
the selected auxiliary value is within

```text
max_{legal a} upper[a] - lower[selected]
```

of the best legal declared auxiliary value. This conditional inequality is
not an unconditional global-NDU improvement theorem. Such an improvement
also needs the original objective, common law/continuation comparison,
baseline contact or old-gap debit, and the relevant physical-error/cost
admission.

## Immutable context and owner lifecycle

This first consumer intentionally binds one complete context:

1. The original frozen Cell definition (including an optional existing role).
2. The complete CellStepInputV1, including run/principal/scope, operation,
   source frontier, objective/model digests, raw observation identity,
   monotonic time, deadline and every candidate mask.
3. The original checkpoint-before digest (ZERO only for an actual absence).
4. Both fixed auxiliary parameters, continuation/payoff contract identities,
   and both signed bounds for every candidate in canonical order.

The domain-separated definition digest commits all these bytes. Its semantic
request includes the new definition digest. A changed upper bound therefore
changes identity even if it does not change the selected candidate.

Binding occurs before admission into a new host-owned lifecycle. It does not
replace a definition in an existing owner, migrate a journal, change a
writer epoch, reset a pending operation, or bypass model request deduplication.
For the directly exercised path the owner starts without a checkpoint. A
nonzero checkpoint digest is only usable if the owner genuinely holds that
checkpoint through its existing authorized initialization/transfer path;
the new constructor is not an arbitrary checkpoint setter.

The seal retains a bounded immutable copy of the input and table. Original
state and encoder methods retain their actual types. The encoder adapter
forwards the original checkpoint/features without rewriting activation.

Role binding precedes auxiliary binding. Nested auxiliary binding and
role-after-auxiliary binding are refused. The role observation/metric methods
now read the existing sealed role through the generic kernel, so a wrapped
role still joins only a committed owner receipt.

## Live and durable consumption

- Owner admission rejects a mismatched frozen scope/frontier.
- Preparation checks the exact input and checkpoint before encoding.
- Inference admission, external model request identity, readback-only recovery
  and pending-state semantics remain the existing code.
- Decision uses only the frozen table when the original gates allow.
- Durable append and cold replay use the same transition checker. For the
  auxiliary profile it rechecks the frozen request, checkpoint, objective and
  model identities, time/deadline and full mask, recomputes the original
  calibration, then checks the actual selected candidate.
- A forged activation-policy winner is rejected before journal append.
- The original commit-time deadline fallback remains authoritative.
- All decision receipts retain AuthorityPosture::DENY_ALL.

Journal framing and receipt encoding are unchanged. The journal header binds
the new definition. Recovery requires the same full definition/table supplied
by its host; the table bytes are not claimed to be serialized in the old
receipt format.

## Finite implementation scope

There are 1..=256 candidates because the original definition admission is
retained. Table count and order must be exact, including Abstain; every lower
bound must be <= its upper bound. The input is bounded by the original
max_input_bytes <= 65,536. Spare Vec table capacity is removed before sealing.

Selection is at most 256 signed comparisons. The extra commit check performs
at most 256 mask comparisons, one original pure calibration evaluation and
at most 256 signed comparisons. Existing journal validation already repeats
the state transition; the auxiliary check does not execute a neural model.
With optional hia-native enabled, the existing calibration API retains its
original native dispatch; this patch adds no new HIA syntax or artifact.

No new dependency or feature is added. In particular the existing
hepta-ndu -> hepta-neuron edge is not reversed. Numeric producers may live
above this consumer and later supply admitted outward bounds.

## Remaining original-goal gaps

The patch is a real decision consumer and owner/replay connection. It does
not install a physical joint-law producer, prove an encoder sufficient,
supply actual terminal/fee data, map all model actions to AuthBus reservations,
or turn the fixed declaration into a trained global controller. The current
production encoder/forward hooks and their costs remain exactly as audited
in f26a2c2d88f5eb14a4ca6aec361a924b13d3f7c0.

A multi-step global-work owner with refreshed tables, or host-authorized
definition transfer, remains a separate implementation. No existing running
Cell is automatically switched to this one-context policy.

## Execution status

SOURCE_ONLY. No Rust parse/compiler/test/formatter, neural model, solver,
native/HIA call, H operation or CI was run by this change author. The five
new Rust tests are definitions awaiting the normal root-owned gate.
