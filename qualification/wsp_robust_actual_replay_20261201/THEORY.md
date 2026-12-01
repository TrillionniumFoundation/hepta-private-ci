# Robust bounds on two original Renewal graphs

This is the first actual graph application of the retained residual and coupled
DAG mechanisms. It keeps their mathematics but uses a new sparse, outward-rounded
binary64 implementation. The preceding checked-i128, at-most-32-state prototypes
remain unchanged. The original graphs have 431 and 549 states. Their original
indices are not topological, so preparation verifies a deterministic bijection
ordered by `(tick, original_index)` and checks every original edge after mapping.

## Declared uncertainty set

The original graph supplies one physical table for each state and action, shared
by all four frozen policy tables. Terminal actions use their original terminal
reward. A continuation action has edges `(p, successor, fee)` and value

`sum p * (V(successor) - fee)`.

For each predeclared radius rho, each physical edge weight may vary by at most
rho times its original weight, truncated below at zero. Terminal rewards may
vary by at most rho. Fees remain fixed. The same physical state/action has the
same uncertain primitives under every policy. The original point model is a
member, so the declared set is nonempty. Structural zero support remains zero.
Weights need not sum to exactly one; the original stored table is not normalized.

The actions remain the stored legal actions on the fixed states throughout this
set. This is a table-policy sensitivity analysis. It is not a proof that a
network driven by uncertain, changing features would keep those same actions.
The radii are predetermined stress assumptions, not statistical estimates of
real environment error or assurances about real financial returns.

## Residual bound

For each policy let v be its saved binary64 values and let eta be the exact
nominal Bellman residual, including original probability-weighted fees. If a
continuation edge has weight error E and upper weight U, reverse induction gives

`e(i) = |eta(i)| + sum E * (|v(child)| + fee) + sum U * e(child)`.

At a terminal action, `e(i) = |terminal(i,a)-v(i)| + rho`. Consequently every
admitted value obeys `|V(i)-v(i)| <= e(i)`. The absolute fee term bounds the same
probability perturbation in reward and transition together; ignoring it would
invalidate the bound. No assumption that the saved values solve exact Bellman
equations is made.

The independent difference interval is
`[vE-vK-eE-eK, vE-vK+eE+eK]`. At a shared physical action, common rewards and fees
cancel, so `D(i) = sum P(i,j) D(j)`. Products of the common nonnegative transition
interval and already completed child difference intervals are summed, then
intersected with the independent interval. At different actions no cancellation
is applied. A shared terminal action therefore gives exactly `[0,0]`, including
the KEEP versus KEEP comparison.

An interval with positive lower bound proves conditional improvement, a zero
lower bound proves conditional noninferiority, and a negative upper bound proves
conditional regression. An interval spanning zero is inconclusive. Whole-model
acceptance requires a nonnegative lower bound; all other outcomes retain KEEP.
The checker does not deploy a model or modify a policy or weight file.

## Numerical domain and independent check

All source values are imported as exact IEEE-754 binary64 words. Each new add,
subtract and product is enclosed using the adjacent binary64 words below and
above the round-to-nearest result. Exact zero identities are handled separately.
The proof assumes ordinary IEEE-754 binary64 arithmetic with gradual underflow;
no fast-math compiler flags are used. Nonfinite input/output, malformed action
masks, truncation, trailing bytes, backward edges and bounded-size violations
refuse rather than creating an accepted result. This arithmetic is an enclosure,
not a claim of exact rational output or equality to the earlier i128 program.

The independent validator reads original graph dictionaries and original saved
actions, not the Rust binary table. Eight new Fraction policy-value passes
compute exact dyadic DAG values. Every node in all four arms and all four radii
is checked against the independent and coupled intervals, and each saved-value
error is checked separately. This validates the original point member at every
radius; the inductive argument, not finite samples, supplies enclosure over the
entire declared uncertainty set. It does not empirically validate that set.

## Scope of the actual cases

Both cases were selected in the earlier study as the worst already revealed
EDIT-minus-KEEP values. They are calibration/diagnostic examples, not fresh test
worlds. All four original heads, including both gradient baselines, remain
frozen. No new candidate, neural forward, gradient, or scientific random draw
was used. All 24 candidate/radius comparisons have a strictly negative upper
bound. The eight KEEP comparisons become exact zero after shared-action
coupling. This closes a real graph admission/numerical application gap and
demonstrates correct refusal. It is not a successful weight repair, new
generalization result, or closure of the larger research objective.
