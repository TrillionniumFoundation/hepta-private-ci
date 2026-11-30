# A single selected sign class and a payoff-safe B49 cell

This proposal follows the failed all-terminal correction study. That study made
one capped active-set attempt per parent and returned no candidate. Its failure
does not establish infeasibility. The new construction is a different, smaller
convex restriction of the same payoff-safe union. It does not repeat the original
solver, search margins, change the shared radius or claim a minimum-norm result.

## Fixed policy semantics

The original six actions are STOP at index0, three continuation actions at1..3,
negative submit at4 and positive submit at5. Lowest original action index wins
every tie. The terminal scores are0, -s, s; true terminal rewards are0, -u, u.
Every statement below requires the original finite arrays, legal STOP and both
submits, and the original antisymmetric terminal pairs. The largest legal
continuation score m is fixed because all147 Q words are protected.

For an old continuation, m>0. If0<m<1, keeping the represented terminal magnitude
at most m preserves the continuation/terminal class and the original continuation
choice, including its lower-index tie. If m>=1, bounded terminal scores cannot
defeat it. The proposal uses a smaller affine-logit slab with a fixed interior
margin; the actual score/argmax gate remains authoritative.

For an old terminal, m<1. A positive old payoff requires preserving the winning
true direction and defeating any positive continuation score. A negative old
payoff with m>0 permits either terminal direction: both have payoff at least the
old negative value. This is a union of two lobes. An unselected state uses its
old lobe; a selected state uses the correct lobe. With m<=0, a negative old
payoff requires no B constraint: STOP, either submit and the terminal class are
all safe. An old STOP with nonzero truth uses the nonnegative-payoff halfspace;
zero remains allowed. Zero truth with m<=0 imposes no constraint; with m>0 one
old-side lobe is retained to preserve terminal classification.

## Selection before numerical optimization

Traverse the original32 GEN worlds in protocol order and rows in original state
order. Select the first old submit with strictly negative true payoff and
strictly positive original occupancy. Do not use measured candidate performance,
optimizer output, a new world, a random seed or another target if it fails.

The target's exact49 little-endian hidden words define one equivalence class
across the complete32-world set. All old wrong submits in that class are marked
for correction, even when a member has zero occupancy. Near-equal features are
not merged. This prevents an artificial conflict caused by requiring an
identical affine input to keep and reverse the same old sign simultaneously.

If this exact class also contains a positive-payoff or STOP terminal with
opposite truth, the selected strict sign conflicts with that state's payoff
protection. Record both original locations and abstain before the LP. The
reported conclusion concerns this shared affine sign cell, not an unqualified
claim that the complete floating-point family or every safe union is impossible.
No target leads to KEEP without an LP.

## One fixed numerical proposal

All constraints have the form A delta >= b on49 B words. The original B dot H
offset is an exact Fraction sum, and each recorded binary64 right-hand side is
rounded outward toward positive infinity. The inverse-score threshold uses the
same declared log1p proxy and margin1e-8 as the prior source. This does not turn
the log/exp approximation or rounded dot product into a sufficient F64 proof.

The LP adds one epigraph variable t>=0, minimizes t and imposes
-t <= delta_j <= t for all49 coordinates. It uses fixed HiGHS dual simplex,
one thread, parallel off, seed0, fixed feasibility tolerances1e-9, fixed
Dantzig edge weights, at most10000 iterations and10 seconds. The local
SciPy1.17.0/HiGHS1.8.0 native binary is pinned before use. No R/7 inner box or
other radius restriction is inserted. A minimizer of the L-infinity proxy is
not a minimum-L2 edit; the exact original shared196-word ball may reject it.
All returned LP vectors, messages, warnings and work prefixes are retained.
Only status0 with finite words yields one candidate. There is no rescale,
margin change, second target, solver retry or fallback optimizer.

## Actual acceptance and the monotonicity boundary

Serialize the complete independent B-only model, reload it and check its full
shared196-word radius exactly using the original Q147-derived radius. Require
all147 Q words and every nonhead model field to remain unchanged. Then use the
original strict head scorer and original full-policy evaluator on all32 graphs.
Every state must keep its continuation/terminal class; continuation actions must
remain identical; every old terminal's true payoff must not decrease; every
selected wrong terminal must be corrected. Original STOP may become a correct
submit. Other wrong terminals need not become correct.

Retain and verify the exact original occupancy and expense words, every stored
F64 value's nondecrease and all failure prefixes. A source-specific induction
can justify monotonic F64 reverse-DAG values only under finite intermediates,
identical continuation choices, the same ordered arithmetic and nonnegative
transition weights. The actual word/ordering gates are required regardless.
A strictly positive occupied terminal improvement need not produce a strictly
positive represented initial-value difference after rounding; report observed
differences without inventing strict gains. Numerical LP failure, an alias
abstention or a rejected candidate does not establish infeasibility of the full
payoff-safe union or of B49 weight repair.
