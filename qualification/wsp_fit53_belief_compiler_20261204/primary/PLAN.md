# Prospective fit53 B49 action compiler

This single primary experiment asks whether a bounded edit of the existing
49-word Belief affine head can reproduce the already qualified terminal-word
permutation actions on the same disclosed 792 complete States. It does not fit
posterior values, claim a new holdout, change the world law or re-run training.
The structural program's outcomes and the representation audit are already
known. An LP proposal is learning from these fixed action targets; it is not
described as no learning.

## Fixed identity and editable domain

Checkpoint fit53 has 4324 network F64 words. The editable indices are
4272..4319 inclusive (`w2[3]`) and 4323 (`b2[3]`). All other 4275 words, the
complete 85-to-48 body, the first three outputs, model physical tables,
metadata, original file and public schedules are protected. Raw/physical
eight-parameter metadata is not an editable executable tensor in this task.

The input model and two native audit files are the exact files used by
`fit53_representation_20261204/SOURCE_BINDING.json`. Targets are their fixed
`candidate_action` values; no target is chosen after compilation. The 49
coefficients per constraint are the native retained hidden words, including
the final bias coordinate 1. No external hidden vector is sent to a runtime
quality guard. All inputs, this plan, helper code and compiler code are sealed
before the primary LP runs.

## Native decoder and threshold construction

The selected source uses
`B = 1 / (1 + exp(-clamp(z, -700, 700)))`, followed by separately evaluated
F64 scores `PUT = 1 - 2*B`, `CALL = 2*B - 1`. Selection starts with STOP index
0 and changes only for strict `>` while visiting indices 1 through 5. Equal
scores retain the earlier index. The frozen continuation outputs occupy 1..3.

For a state let m be the maximum legal score among indices 0..3, and let k be
its first maximizing index. Thus m >= 0. A target in 0..3 must equal k. If
m >= 1, every finite native Belief logit preserves that early winner; a terminal
target is impossible because terminal scores never exceed 1. If m < 1, ideal
real arithmetic would allow an early winner for
`-log((1+m)/(1-m)) <= z <= log((1+m)/(1-m))` and require strict outside
inequalities for PUT/CALL. This formula explains the geometry but is not used
as an exact floating decoder inverse. Native sigmoid rounding saturates before
the explicit clamp and can shift the boundaries, especially near m = 1.

A small fixed Rust 1.95 helper, run on the same Linux host as native validation,
copies the exact selected sigmoid/score expressions. For each distinct stored
m < 1 it performs bounded binary search in ordered finite F64 words over
[-700,700]. It records the first z where PUT <= m, the last z where CALL <= m,
the last z where PUT > m, and the first z where CALL > m. It also verifies the
adjacent-word boundary predicates and clamp endpoint values. The helper does
not load a model, change weights or evaluate quality. Its output is a
source-bound numeric proposal aid, not a substitute for the actual scorer.

Use a fixed logit margin delta = 2^-20. For m > 0, early target constraints
shrink both native admissible boundaries by delta. PUT's upper logit boundary
is decreased by delta; CALL's lower boundary is increased by delta. The inner
bound words are rounded conservatively. If a tiny-m early interval disappears,
that is an infeasible instance of this predetermined margin class, not a
reason to relax delta. For m = 0 and an early target, impose exact real z = 0;
the final native serialized dot must also produce the exact tie required by
the original decoder. This is an explicit zero-margin tie exception, since
strictly beating both opposite terminal scores with STOP is impossible.

The real linear expression uses exact F64 hidden coefficients. The native dot
uses separate products and left-to-right sums; LP feasibility alone therefore
does not prove the native action. Full native readback is mandatory. Any
infeasibility conclusion is limited to this threshold helper, margin, frozen
linear head and budgets. It is not impossibility of all F64 native heads or the
full neural network.

## One primary LP and fixed budgets

Let d = candidate_head - original_head. Minimize sum(abs(d)) subject to the
action inequalities, max(abs(d)) <= 16 and sum(abs(d)) <= 128. Bias is included.
Use one SciPy/HiGHS LP solve with primal/dual feasibility tolerances 1e-9 and
finite time limit 60 seconds. There is no shrinkage/menu search, new split,
posterior-regression objective, alternate candidate selection or retry with a
different margin/budget. If the numeric solver reports infeasible, retain its
status and the exact constraints. If possible, a separately verified exact
Farkas certificate can strengthen that finite linear claim; a solver status
alone is not a proof.

After solving, serialize the 49 new F64 words, reload them and recheck every
constraint and both budgets using exact rational arithmetic on represented
words. No tolerance can authorize a budget violation. A failure here rejects
the proposal. Record source construction, threshold-helper, LP, serialization,
native validation and total measured costs separately.

## Conditional native validation (only if the primary yields a candidate)

Use the existing selected full Runtime CI executable at source commit
1eaaf500e4cbe026ad17dbe411c2ae59ba6ed414, with a new private Linux policy/state
and the normalized full-network policy guard. Its SHA is
7bf3ea2506fd580ffd8849f3dfe26ce931578a9a2bb264977584aec5ee95c238.
The terminal-only CLI cannot admit edited network words and will not be reused
or mislabelled as a weight-edit validator. If full-state scorer observations
are not exposed by this binary, a narrowly appended read-only audit wrapper
must call the exact selected native core, retain its source patch and compiler
identity, and make no arithmetic substitution. Do not weaken the owner API.

Validate the reloaded candidate on all 792 internally generated complete
States, require exact target-action equality, exact protected-word equality,
and evaluate the full normalized finite-DAG policy difference. Retain model
and public identity, score words, legal masks and the complete state coverage.
Use declared edit cost 0 and minimum net gain 0 as a research comparison;
these do not certify operational costs or financial returns. The maximum
native Euclidean update radius is 128, implied by the stricter L1 budget.
Use the native immutable artifact roundtrip and verify complete original-byte
restoration even after success. Do not adopt a live model.

Two fixed controls accompany a feasible candidate: original no-op head, and
the candidate's 49 head words negated as a deliberately wrong terminal-direction
control. Do not pick a different negative control after observing results.
Both are scored on the same full finite domain and retain their own receipts.
The no-op must have unchanged actions/zero exact policy change; the wrong head
must fail target-action equality. A negative control's pooled utility alone is
not the definition of an action-compilation pass.

No new worlds, gradients, encoder fitting, provider/GPU training, current-service
configuration reads, historical-job edits or live activation are permitted.
If the primary LP is infeasible, do not launch repeated native quality runs.
