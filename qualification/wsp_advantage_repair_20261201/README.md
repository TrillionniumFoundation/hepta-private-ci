# Advantage-constrained Q147 weight repair and independent confirmation

## Actual result

Two nonzero weight repairs were constructed from the real fit53 Renewal
checkpoint. They remove the two previously diagnosed WAIT-to-READ losses: both
repaired policies have exactly the KEEP initial value on both calibration graphs.
The whole 980-state calibration set selects no action with negative exact KEEP
advantage. The body, B49, event semantics, task and physical tables are unchanged.

This local repair does not establish generalization. A single new post-seal draw
of 64 IID and 64 OOD worlds was evaluated completely, with six fixed heads. The
repaired direct direction still has a negative IID mean; it creates two severe
OOD declines where its original direction had none in this particular draw.
The repaired damped-gradient direction has positive means in both domains, but
two IID declines exceed 0.05. Every new candidate fails the fixed statistical
adoption rule. No model was deployed or registered as an accepted improvement.

| Head | IID mean change vs KEEP | IID losses / 64 | OOD mean change vs KEEP | OOD losses / 64 |
|---|---:|---:|---:|---:|
| Original EDIT | -0.0107142301 | 9 | +0.0026021893 | 0 |
| Original GD128_FULL | -0.0226208926 | 28 | -0.0044036482 | 6 |
| Original GD128_EIGHTH | -0.0144106369 | 8 | +0.0035396893 | 0 |
| REPAIR_EDIT | -0.0077873791 | 9 | +0.0008166702 | 2 |
| REPAIR_GD128_EIGHTH | +0.0046485897 | 2 | +0.0102507582 | 0 |

The new direct repair's worst IID/OOD differences are -0.21142944/-0.36695532.
The repaired damped-gradient direction's worst IID difference is -0.09482406.
These are complete outcomes from the predetermined draw, not selected examples.
The original 6,592-world candidate failure remains unchanged.

## Construction and mathematical guarantee on calibration

For each saved calibration state s, independently solve the original KEEP policy
on the full original weighted DAG using Fraction arithmetic. For every legal
action a calculate the exact one-step advantage

`A_KEEP(s,a) = r(s,a) + sum P(s,a,t) V_KEEP(t) - V_KEEP(s)`.

Actions with strictly negative advantage are forbidden for the repaired policy
on this calibration set. The fixed terminal scores have zero editable
coefficient. For each forbidden action, form the affine incumbent-minus-action
score margin using the original H49 row. Preserve half its original nonnegative
margin. This produces 1,136 half-space constraints on 147 editable continuation
weights; the zero edit is feasible. For each of the two original target deltas,
solve the convex Euclidean projection onto this feasible set with SLSQP and
explicit analytic Jacobians. This uses numerical optimization, but no neural
backpropagation. Solver convergence is not presented as an exact optimality proof.

After rounding into a complete checkpoint, test the exact original common norm
budget, protected fields, and actual selected actions. A predetermined halving
sequence handles numerical failures; both candidates passed at the first scale,
without any halving. Both solves reported success after two iterations. The
direct repair norm is 0.08380000106180453; the damped-gradient repair norm is
0.03246398089412326.

The actual action check supplies a stronger useful fact than small optimization
residuals. On every calibration state, `A_KEEP(s, pi_new(s)) >= 0`. For a finite
nonnegative DAG,

`V_new - V_KEEP = A_KEEP(s, pi_new(s)) + P_new (V_new - V_KEEP)`.

Reverse topological induction proves noninferiority at every state of those
graphs. The value readback confirms the two initial gains are exactly zero:
the original large losses have been repaired to KEEP's value. This guarantee is
conditional on those complete graphs and their fixed semantics. It does not
extend automatically to unseen worlds, other heads, dynamic representation
changes or a real market.

## Independent confirmation and costs

Both complete candidate checkpoints were sealed before one 4,096-byte entropy
draw. All 128 new worlds were retained; there were no duplicates within this
draw, replacements, dropped worlds or changes to candidate parameters after
seeing confirmation results. The source distribution is the original supplied
Renewal law; no external packet contents or trading data are involved. Independent
sampling does not claim a complete audit against every historical schedule.

Each world shares one complete graph and one hidden representation across all
six heads. The experiment performed 128 hidden forwards over 59,256 states,
768 head evaluations, 768 policy DPs and 128 reference optimal-value passes.
The measured complete confirmation body used 21.904644 CPU seconds and
21.974263 wall seconds. Solver and other preparation costs are separate. The
two target-specific construction sections used 0.136759 and 0.119428 CPU seconds;
these include verification and serialization and do not include historical
training costs. No equal-total-compute superiority over training is claimed.

An independent complete readback verifies all 384 per-world members and
recomputes 768 exact Fraction policy values from the retained original graph
words and selected actions. It checks 355,536 actions and values. The largest
saved-value arithmetic discrepancy is 2.264220712612032e-16. That independent
pass used 2.946203 CPU seconds and performs no new neural forwards or selection.

The fixed Hoeffding bounds are deliberately distribution-free and have little
power at 64 worlds per domain. They are retained as specified, not replaced with
a more favorable test. The observed severe declines independently fail adoption.
Positive descriptive means in the repaired-gradient arm are promising evidence
for further research, not a successful final gate.

## Interpretation

The experiment demonstrates a concrete path from weight-level diagnosis to a
nonzero, finite, fully reloaded repair. It also exposes the remaining defect:
pointwise safety on two graphs is insufficient coverage for the new state
distribution. More cycles of the same proxy regression are not an answer. The
next method needs a justified feature-region/transition uncertainty set, broader
calibration constraints, or a separately qualified online value guard. Each
would require a new frozen candidate and a new independent confirmation.

All private graphs, hidden arrays and complete checkpoints remain in the private
evidence package. Only source, protocol, aggregate results and hashes are public.
