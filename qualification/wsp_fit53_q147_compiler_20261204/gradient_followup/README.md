# Q147 gradient follow-up: converged training matches direct editing

One prospectively frozen projected-FISTA fit of the actual fit53 continuation
readout matches the direct Q147 LP edit's native policy quality exactly. Both
comparisons against the original checkpoint and accepted B49 checkpoint have
the same complete cohort-quality objects and the same interval endpoint words.
The original CI Runtime owner accepts the gradient endpoint and restores the
entire original container. The gradient loss is exactly zero on reloaded F64
words, so insufficient convergence cannot explain this equality.

This is a source/evidence follow-up to the separately qualified normalized-law
Q147 compiler. It preserves the primary plans, candidate and measurements. It
does not rerun or relabel the older raw-law appended-Q147 experiment.

## Same information and edit domain

The full 792-state normalized graph and primary LP result were already known.
The fixed targets are the primary effective-action dynamic program's selected
policy. No unseen holdout is claimed. The gradient input is the identical 651
action rows, with exact F64 coefficients and the same downward-rounded F64
internal 2*delta bounds. Final acceptance remains the primary exact original
delta=2^-20 bounds. The three Q affine rows are ordered as [48 weights, bias]
for each row; serialization explicitly maps them back to the separate w2/b2
arrays. No LP candidate weights enter the input builder or optimizer.

The accepted B49 head, encoder and other inputs stay fixed. Starting Q values
are the original checkpoint's Q heads, which B49 did not change. Only 147 Q
words may change, with L1 <=128 and L-infinity <=16 relative to B49. The other
4177 network words are protected relative to that source. Combined distance
from the original checkpoint is separately checked against the existing native
owner's L2 radius 128; a Q-only bound is not substituted for that check.

`PLAN.md` SHA
`92729a1b9b57327a48bcf9a529e648dd2aee569ea94f9e8acd383eb0d46f8de7`
and `SEAL.json` SHA
`e3f6f571ce1d15f7321dcc9c55d44d6d240c16cec01a75695ac9301e77795686`
were frozen before any Q147 gradient update. The numerical code was independently
reviewed. `numeric_derivation.patch` shows the small changes from the already
qualified B49 comparator: dimension and an input-derived Lipschitz bound.

## Fixed algorithm and strict convergence result

Minimize the convex objective f(d)=||max(A d-b,0)||²/(2*651) over the same
box/L1 budget. The step is 1/L, where L is the smallest power of two above the
exact rational Frobenius bound ||A||F²/651. This rule gives L=16. There is one
FISTA run from d=0, no restart, line search, seed sweep, alternative method,
LP initialization or best-iterate selection. Projection is the same fixed
64-bisection numerical box/L1 projection used for B49; no ideal exact-projection
rate is claimed for the machine trajectory.

The caps were one million iterations and 300 cooperative training seconds.
Every 1000 steps, the current iterate was checked against maximum internal
residual <=delta/4. The run stopped at 52000 iterations after 2.368944 seconds
of training (2.357979 CPU seconds). All 147 finite-difference controls and
three projection controls passed. The final F64 endpoint has **exact internal
squared-hinge loss zero**, zero original-delta violations and exact budget
compliance. Since f is nonnegative, this is a strict global zero-gap witness
for the declared finite convex loss, not a proof of minimum L1 or global
optimality for every neural architecture or environment.

The primary LP endpoint has 18 tiny internal violations against the unrounded
rational 2*delta RHS. Under the identical downward-rounded A/b words used by
this comparator, it has 20 and f=7.508675397208803e-33. Its original-delta gate
continues to pass exactly. These observations are not numerical failures of
its already accepted final specification. The fixed LP reference was evaluated
outside the optimizer after gradient fitting and did not alter any candidate.

## Actual native comparison

| Property | Q147 direct LP | Fixed Q147 gradient |
| --- | ---: | ---: |
| Editable Q words | 147 | 147 |
| Q words actually changed | 46 | 147 |
| Total words changed from original, including fixed B49 | 58 | 159 |
| Q L1 displacement | 59.99298169967596 | 92.6559387590049 |
| Q L-infinity displacement | 7.354941818286695 | 4.780886080684052 |
| Exact final action violations | 0 | 0 |
| Native target matches against original | 792/792 | 792/792 |
| Native target matches against B49 | 792/792 | 792/792 |
| All-state gross noninferiority vs both baselines | passes | passes |
| IID root gain from original | [0.009269838034816832, 0.009269838038909985] | identical words |
| OOD root gain from original | [0.5005661181410131, 0.5005661181529718] | identical words |
| Uniform mean gain from original | [0.2549179780879149, 0.254917978095941] | identical words |

The exact qualified reader regenerates each state graph and scores the complete
checkpoints. It accepts public schedules, not a caller's hidden vectors or
graph. In both baseline comparisons, all 792 target actions match; state keys,
legal masks, branch words, endpoint bands and unchanged Stop/Put/Call score
words are checked. Targets are reconstructed from the constraint descriptions
bound before training; leaves without continuation keep the fixed terminal
winner. Thus no target is selected after observing gradient quality.

The original full CI Runtime owner executes one immutable-artifact roundtrip
with the same implementation pin and unchanged guard. It accepts all 159
combined changed words, confirms the candidate payload and reproduces all
419464 original bytes in a restore artifact. The source and active pointer
are never changed. The owned Runtime exits on EOF and is reaped. All 37
recorded checks pass; the prior input packet and every newly captured input
are re-read unchanged at the end. This is not live deployment, live-pointer
rollback, a crash-compensation experiment or a new control sweep.

`QUALITY_EQUALITY.json` binds both original native result files and proves
equality of the three complete quality objects: reader vs original, reader
vs B49, and full owner. Native row responses still differ in Q score words;
the claim is equal actions and value-quality objects, not identical weights
or identical full responses.

## Cost and interpretation

| Phase | Recorded wall seconds |
| --- | ---: |
| Primary LP solve | 0.130780 |
| Primary LP complete construction/solve/exact process | 1.078732 |
| Gradient input binding | 0.278313 |
| Gradient process including arithmetic and exact endpoint checks | 2.792711 |
| Gradient fit, included in that process | 2.368944 |
| Gradient arithmetic/control preparation, included | 0.236200 |
| Gradient serialization/exact checking, included | 0.176266 |
| Independent endpoint comparison and full candidate construction | 0.562123 |
| Gradient complete native comparison/restore procedure | 0.403513 |
| Reader vs original, included in native procedure | 0.046866 |
| Reader vs B49, included in native procedure | 0.046794 |
| Owner client roundtrip, included in native procedure | 0.145472 |

The loader's 2.919664 seconds includes the numeric process and is not another
fit. Common native graph/feature construction, original Runtime CI build,
qualified reader build, mathematical derivation and transfer overhead are not
included in optimizer-only times. These are individual recorded executions,
not a repeated hardware benchmark. Both fits are small CPU operations; the
data do not support an expensive-training explanation for this finite readout
task. The direct LP produces a sparser, smaller-L1 edit; the gradient endpoint
has smaller L-infinity displacement. The optimization objectives differ in
their secondary goals, and the converged native quality is equal.

The initial attempt to write the prospective seal encountered ENOSPC before
any gradient update. Its empty file and `ENVIRONMENT_FAILURE.json` are retained.
Available space subsequently recovered; no experiment files were deleted.
The complete seal was then written, fsynced and read back before the single
fit. This environment failure is not hidden or counted as a gradient trial.

No Colab/Kaggle allocation or submission was made for this Q147 run. The prior
B49 Colab/Kaggle unknown-effect ledgers remain unresolved and were not bypassed.
The authorized current cloud executor CPU ran the fit with one observed BLAS
thread; ROG only ran the already qualified native binaries. Peak measured RSS
was 33668 KiB. No GPU or encoder training was used.

## Limits and verification

This is a disclosed two-world normalized stored-T/C endpoint-law task. The
selected-policy root enclosures coincide with the primary computed restricted
and unrestricted oracle enclosures; their interval widths still bound any
unresolved real-value tie. This is not exact optimality for an arbitrary
environment, a full First-Passage/Reset law, externally authenticated dynamics,
complete NDU, independent operational-cost calibration or held-out generality.
Research edit cost is declared zero for the comparison, not measured financial
profit or free computation.

Run `python verify_bundle.py` for aggregate/package consistency. With retained
private inputs, add `--private-task PATH --primary-task PATH`; it verifies all
651 exact endpoint constraints, parameter mapping/protection, 1584 retained
native rows and quality-object equality without optimization or inference.
The `independent_primary_review/` directory retains the separate no-import
rational reconstruction of all 792 primary DP targets/value bands and 651
constraints. Actual checkpoint arrays, State rows, final head bytes and raw
MCP requests remain private and are bound by `PRIVATE_EVIDENCE_PINS.json`.
