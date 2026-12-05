# Matched terminal-preserving constraints: fixed gradient comparison

This is designed after the T compiler and its sole native qualification. It
uses exactly the selected T target and action halfspaces; it is not a blind
algorithm choice or a gradient comparison to the old 31,797-row finite-cost
joint system. No existing blind quality is read for this design or training.

The T compiler evaluated its entire previously fixed menu: 19 primary LPs,
5 exact contradiction constructions, 6 structural exclusions and 14 exact
proposals. Its fixed first-passing rule chose index 2, TRAIN ordinal 43 / global
State 19506 / SUBMIT1. The complete menu cost was 69.873260599 seconds, including
5.114563710 seconds construction. The selected LP alone cost 1.942826243 seconds;
reporting only that favorable number as the entire discovery cost is forbidden.
The sole candidate's later native qualification cost 30.644439814 seconds.
These are observed single-run timings, not a universal speedup estimate.

## Information and numerical domain

Both methods begin at zero displacement from trained608e. Input only the
34,876 common T preservation halfspaces plus the selected target's 2 variable
comparisons, for 34,878 rows on 147 Q coordinates. Separately recheck the 38,212
common immutable terminal comparisons plus 2 target comparisons. The action
system includes the original linear and original C0-NDU admissibility facts
and the restriction that a newly chosen action must be immediate SUBMIT.
Neither method reads an LP solution, dual, candidate checkpoint, candidate
slacks, candidate native score or any fresh/held-out quality.

The original model SHA is
608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937.
COMMON_LP.npz SHA is
032ac122cab7f55361ce819f42e28fad4a513ea7c40ec7d159569ca2d16f4b67.
02.TARGET.json SHA is
20a6441a808ba2491622b0b2a675fed7f2395b23c8e593a6ae03b5c77fd15e62.
The matrix contains only the common action rows; the 295 LP auxiliary rows
are separate arrays and are not treated as gradient loss examples. The
gradient uses the same numerical projection onto L-infinity<=16 and L1<=128.
All 147 coordinates include each head's 48 weights and bias. The other 4,177
neural words, encoder, Belief and non-network fields remain fixed.

Final original delta=2^-20, internal optimization delta=2^-19, and the per-Q
roundoff bound 2^-35 are unchanged. Before training, independently rebuild all
coefficients and exact original-margin right-hand sides from the actual F64
hidden words, source Q weights, original native terminal scores and constraint
descriptions. The stored internal right-hand side must be exactly its
one-directional downward F64 rounding. The full final serialized candidates
are checked again with exact rational arithmetic, including the original
margin, budgets, word/field protection and actual squared hinge objective.

## Two unchanged first-order algorithms

Reuse prior_train_once.py byte-for-byte, SHA
07785606337baf188b17aafa7689c51f2b241b0657d1ff67dafb58c78fae2092.
Run projected FISTA and projected Adam once each. Adam remains learning
rate .01, beta1 .9, beta2 .999 and epsilon 1e-8. FISTA retains the same induced
norm-product step and momentum recurrence. Projection remains the same
80-iteration numerical box-plus-L1-ball proposal. No hyperparameter search,
restart, LP warm start or additional optimizer is allowed.

Each method has at most 50,000 steps, 180 CPU seconds and 240 wall seconds.
Every 250 steps, the unchanged training-only criterion max internal violation
<=delta/4 may stop that method. Preserve the actual step count and stop reason.
Only the final iterate is serialized for qualification; intermediate retained
diagnostic snapshots are not a candidate-selection menu. Actual numerical
projection and step arithmetic are not claimed to inherit an exact convergence
rate. Squared hinge loss is nonnegative, so its exact serialized value is an
objective-gap upper bound for a budget-feasible final candidate.

The direct compiler solves feasibility with a minimum-L1 secondary objective;
these gradients minimize a soft squared-hinge violation objective. They share
information, starting model, constraints and parameter budgets, but not the
same secondary objective. Failure within a fixed computational budget cannot
show that gradient training is intrinsically unable to fit a feasible system.
Construction costs, full menu search, training, exact checking and native
checking are reported separately without discarding failed attempts.

## Completion and resource contract

This job makes zero model calls, new draws or LP calls. Both final budget-feasible
candidates are retained even when the margin gate fails. A separate prospective
native plan will evaluate both against all 64 TRAIN worlds with linear and
all-cost readers. Neither final model is discarded or replaced using quality.
Complete hashes must be fixed before the parent's genuinely new holdout draw.

Use the already observed ROG /usr/bin/python3, NumPy 2.3.5 / SciPy 1.16.3, one CPU,
2 GiB address space/cgroup memory, nice 19, outer timeout 630s. Whole-job CPU
soft 450 / hard 465 and wall 600 include construction and exact checks. Initial disk
free>=256MiB. The original per-method limits stay 180 CPU / 240 wall. Source and
input identities, including this PLAN, are checked again at completion or failure.

The full Runtime all-cost owner build has resource priority. This plan can be
prepared and reviewed while that build runs; training will wait for an explicitly
observed resource window. Existing unresolved provider ledgers are not resubmitted
or reallocated. No live model, artifact, controller, transaction or trading state
is changed by this isolated comparison.
