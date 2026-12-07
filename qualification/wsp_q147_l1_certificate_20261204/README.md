# An exact near-minimum L1 certificate for the existing Q147 repair

The existing 46-coordinate Q147 edit is within **0.002342397894 L1 units** of
the minimum in its frozen 651-inequality affine action class. The exact bracket is

\[
59.99063930178274\;\lesssim\;\inf\lVert\Delta Q\rVert_1
\;\le\;59.99298169967596.
\]

Displayed decimals summarize exact fractions retained in `output/RESULT.json`.
The rigorous gap is at most **0.0039044532% of the candidate's L1 displacement**.
Both the primary proof and a separately written, standard-library-only checker
reconstructed the 651 rows from the retained native hidden words and matched
every exact bound. No new candidate, policy execution or quality evaluation was
performed.

**The predeclared absolute gap target of 0.001 was not met.**
`diagnostic_target_pass=false` remains in the frozen result. The certificate is
valid with its actual, slightly wider gap; no second witness solve was run.
The already recorded **18 violations of the stricter internal doubled margin**
also remain. Final margin `delta=2^-20` is exactly feasible after F64 serialization.

## What is held fixed

The starting point is the historically derived continuation incumbent
`d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c`,
with the previously accepted 12-word Belief change held fixed. The actual
compiled candidate is
`1ef287f2a0bbe286116d85167541371377b3e17a6e18846c4447d5e9d9d109f7`.

This historical incumbent is different from the recovered training-final model
`608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`:
all 147 Q words differ, while the other neural words and non-network fields are
the same. The present cost is measured from the derived Q head, not from untouched
training. The B49 head is fixed, so this is not joint Belief/Q minimum cost.

The original candidate and matched gradient comparison are documented in
[the Q147 qualification at a fixed commit](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/dacfb7c4972f3ac1db61a71b6e48e0132a919bd9/qualification/wsp_fit53_q147_compiler_20261204).
That experiment uses two historically exposed schedules and the checkpoint's
own normalized learned T/C environment. Its finite-model native certificate is
not replaced or expanded by this norm proof. In particular, the separate
[clipped Q32 NDU study](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a73409d59a9c03a4c9feef38dee0dad2521cc83b/qualification/wsp_ndu_cost_only_20261204)
retains two OOD zero-cost-state regressions, or ten augmented-state regressions,
relative to B49 under that different objective.

## The proof

Let `d` be the 147 exact F64 word differences, ordered as three blocks of
48 coefficients followed by the corresponding bias. The frozen feasible region
requires `Ad<=b`, `|d_j|<=16` and `sum |d_j|<=128`. The candidate passes every
final-margin inequality, changes exactly 46 Q coefficients and preserves all
4,177 other network words relative to the B49 input.

For any nonnegative multiplier `y`, weak duality gives

\[
L(y)=-b^Ty-16\sum_j\max(0,|(A^Ty)_j|-1)
\le\inf\lVert d\rVert_1.
\]

The residual term is essential: it compensates exactly for floating-point
violation of the usual dual constraint `||A^T y||inf<=1`. No approximate
feasibility assertion or tolerance is used. `THEOREM.md` derives this formula by
minimizing the scalar function `|x|+s*x` over `[-16,16]`.

The original successful HiGHS call did **not** archive its dual multipliers.
This study therefore makes **one new NNLS call** to propose a multiplier, not a
new model. It uses the candidate's 46 nonzero coordinates and the 47 near-active
rows selected by the prospectively frozen exact threshold `2^-30` against the
internal doubled-margin RHS. Of those proposed multipliers, 46 are nonzero.

The same predeclared witness is also scaled along a single nonnegative ray.
The 147 nonzero-coordinate breakpoints together with zero and one give 149
exact rational trials. This is a finite algebraic calculation, not a second
optimizer or an adaptive model search. The unscaled bound is
`59.990639301779744`; the selected ray bound is `59.99063930178274`.
Both complete witnesses and all scale evaluations are archived.

The actual serialized candidate supplies the upper bound. The independent
checker bit-decodes F64 words, independently reconstructs all 792 state identity
bindings and 651 constraints, verifies the 295 epigraph rows, and evaluates the
coordinate infimum as `min(0,16+16*s,16-16*s)`. It imports neither the original
compiler nor the primary checker, NumPy or SciPy.

## What the small remaining gap means

The existing candidate was proposed for a doubled internal action margin, while
this minimum-cost problem uses the original final margin. The exact diagnostic
decomposition in `GAP_DECOMPOSITION.json` separates the Lagrangian gap into
weighted final constraint slack and box-conjugate slack. In particular,
`delta*sum(y)` is approximately `0.0023423978864091665`, explaining almost all
of the reported `0.0023423978932173993` gap. Weighted internal slack is retained
with its sign; this calculation does not turn the internally infeasible candidate
into a feasible one or change the original acceptance margin.

This proof does not show minimum support (L0), minimum displacement from the
training-final model, a minimum over every native nonlinear policy, or any
generalization/market-return guarantee. It is a sharp certificate for one
explicit sufficient affine class with fixed features, fixed targets, fixed
Belief, fixed box and final margin.

## Observed resource cost

| Phase | Elapsed seconds | CPU seconds |
|---|---:|---:|
| One NNLS witness call | 0.001083089 | Not measured separately |
| Primary reconstruction and exact certificate | 1.392233200 | 1.391770699 |
| Independent exact reconstruction and check | 0.988402396 | 0.982087429 |

The supervisor measured 1.506551476 and 1.041987535 seconds for the two complete
child processes. The work used one low-priority CPU in the existing cloud
executor, with a 1 GiB address-space cap and 45s CPU / 60s wall limits. It made
no Colab/Kaggle allocation, used no GPU and uploaded no checkpoint. The 6.84 MB
of already present source/input bytes were read in place. These timings exclude
human/agent reasoning, original model fitting and publication overhead; they
are not an end-to-end research cost claim.

## Reproduction and archive checks

`python verify_archive.py` checks every publication manifest entry, frozen
source pins, witness/result identities, exact scalar-ray algebra and agreement
with the independent audit. It explicitly **does not** reconstruct private
hidden-state inputs from their hashes.

Full reconstruction requires the twelve immutable inputs identified by
`PRIVATE_EVIDENCE_PINS.json` and the original `PLAN.json`. `verify.py` is the
actual frozen independent checker; `VERIFY_BINDING.json` binds its result and
witness inputs. With those files at the recorded paths, its recorded command
can be replayed in an empty output copy. A new replay must retain its own receipt
and must not overwrite these historical outputs. Relocating private inputs
requires a separately recorded path-binding plan, not editing this sealed plan.

No live Runtime, model pointer, service or guard is changed. Repository CI is
a separate gate and is not claimed to have passed.
