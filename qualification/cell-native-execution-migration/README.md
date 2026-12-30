# Explicit native forward execution migration

This package continues the exact previous research-owner checkpoint and changes
only MEM's admitted inference provider and numeric/composition identity. The
original exact `SemanticComponent`, original intent/receipt machinery, population
plan, trained head, PRED, semantic objective, update rule and evaluator profile
remain in place. It is a trusted Python research extension, not the main Rust
production owner or an independent evaluator authority.

## Why a separate operation is required

The original local-head update validator freezes the numeric profile and
composition. The runner first demonstrates that ordinary joint model adoption
still refuses the native backend even with a matching model qualification.
The existing learning-rule migration permits only update-rule changes. Neither
operation is relaxed or impersonated.

`ExecutionCellOwner.migrate_execution` is a separate, fixed-capacity operation
with its own explicit evaluator decision. Its immutable envelope names exactly
the source and target identities, native implementation contract and unchanged
population plan. A dedicated transaction changes the current MEM identity,
anchor epoch/state, checkpoint and cohort version, then resets its native trace.
It records the new execution version and receipt in that same SQLite database.
These records are checked against the original `population_current` truth on
every new transaction and reopen. No `_population` replacement or global method
patch is used. Future unrelated policy/model evolution is outside this narrow
envelope; existing acknowledgment replay remains available.

The source head's parameter-training lineage and its legacy training-predecessor
field are preserved verbatim: no new training occurred. The new bundle generation
and provider identity are accompanied by an explicit **execution predecessor**
in the execution version and migration receipt. This separate research lineage
is not claimed to be the main Rust bundle cutover format. Its Reset transition
is performed by the original Python state-owner methods and the pinned native
eligibility adapter. MEM counters and eligibility reset; PRED and training-row
consumption do not change.

## Actual native and host work

`NativeQ24SemanticPool` is a newly constructed explicit provider supplied to the
exact original `SemanticComponent`. Its model binding commits its provider
source and native source/Core/ELF/ABI, while its numeric profile commits the exact
feature and output rules. The original provider is not monkeypatched under its
old identity. All five parameters and their symmetric two-logit head bytes stay
fixed. The frozen library is verified before loading and invocation; no host
fallback supplies native results.

The HIA function returns a raw signed Q48 accumulator `A`, a rounded Q24 logit
and a class choice. **The outward logits are `[-A/2^49, A/2^49]`.** Original host
softmax supplies probabilities, and original CTRL compares probability-dot
values for the two physical actions. Rounded Q24 output and raw class choice
are diagnostics. Neither is substituted for the full CTRL decision.

For the fixed five parameters and admitted cue magnitude at most four,
`abs(A) <= 4*Q*sum(abs(theta_q24[:4])) + Q*abs(theta_q24[4]) < 2^53`.
Thus conversion of A to binary64 and power-of-two scaling are exact. There is no
extra final-Q24-rounding error term. Three deterministic Diophantine cue fixtures
produce raw accumulators -1, 0 and 1, while all rounded Q24 logits are zero. They
check that the provider actually retains raw numerical semantics.

For real sigmoid probabilities, cue quantization gives

`delta_p <= sum_j(abs(theta_j)*abs(xq_j/Q-x_j))/4`.

For each identical realized PRED probability vector, the exact ideal CTRL value
changes by at most `delta_p`. The two-action value margin changes by at most
`2*delta_p`. The runner additionally checks each actual host probability against
an 80-digit calculation and each CTRL dot against exact Fraction arithmetic,
with fixed allowance `eps=1e-12`. It uses the conservative effective bound
`delta_p + 6*eps` per action and twice that value for the action-value margin.
A sufficient host margin must preserve the physical action. All other observed
action differences remain in the report without retrospective filtering.

References are strictly host-only: exact Fraction dot products, Decimal sigmoid,
the original hosted LocalHead and the same realized PRED probabilities. Native
counters surround the references to check that they execute no native work.
Exact replay can recompute these host references; zero new native calls does
not mean zero computation.

## Qualification order

The previous phase-1701 checkpoint, all input files and old receipts are checked
against its exact evidence manifest. An isolated experimental continuation copies
that immutable checkpoint into one working `owner.sqlite`, preserving its full
history. It does not open a second model-authority store. A host MEM anchor probe
creates nonzero original owner counters; the prior trace is also nonzero.

Before cutover, the native candidate is checked on a fixed prefix of the already
observed phase-1701 cases (four in development, sixteen formally), plus the three
tiny-margin fixtures. These inspected cases qualify compatibility only. Wrong
Core, parameters and numerical profile; missing execution decision; ordinary
local-head adoption; old cohort; and stale predecessor must all be refused with
unchanged database digests and zero native calls for the rejected operation.

After acceptance, all sixteen old serving receipts are replayed under their
original identities with zero new owner intents or native calls. New phase 1801
(development 1800) is generated only afterwards. A child process commits its
first native-driven case and exits 76 before its normal reply. New processes
recover, continue, and replay all new cases with zero extra native forward calls.
Each child also checks exact replay of the old host anchor result. Inference-only
successor serving does not update eligibility or parameters; no derivative through
the quantized feature map is claimed.

Formal expected calls are 19 compatibility/tiny-margin calls plus 16 successor
forward calls. Oracle and replay calls are zero. A failed prefix is preserved,
not overwritten. New observations are descriptive; no new efficacy confidence
statement or architectural/RSI advantage is inferred.

## Reproduce

Use NumPy and Linux x86-64, the f63 research checkout, exact b983 source files,
the previous formal native-policy-consumer run (or its reconstructed evidence),
and the frozen native-inference `linear.so` and `linear.core.json`.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B qualification/cell-native-execution-migration/run.py \
  --research-root /absolute/f63-checkout \
  --upstream-source /absolute/b983-source \
  --predecessor-root /absolute/native-policy-consumer-formal \
  --forward-library /absolute/native-inference-formal/linear.so \
  --forward-core /absolute/native-inference-formal/linear.core.json \
  --source-commit <exact-published-40-character-commit> \
  --output /absolute/new-execution-migration-result
```

Before source publication, `--development` uses the fixed four-row development
phase and permits an uncommitted package snapshot. The formal path verifies all
eight package files against its exact Git source commit; publication itself must
be attested separately. Both dependency source packages remain pinned. Native
artifacts are reused, not rebuilt. Original sigmoid, PRED GRU, ownership,
transactions and evaluator callbacks remain hosted work.
