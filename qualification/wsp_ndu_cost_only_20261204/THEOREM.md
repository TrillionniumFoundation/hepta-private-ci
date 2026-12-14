# Cost-only unit-discount NDU on a fixed complete finite DAG

This is a new, explicit research objective on already disclosed native fit53
graphs. It is not a statement that production NDU, market utility, or the
previous linear policy guard uses this objective. No new learned policy is fit.

## Contract and exact quantization

Let `S=2^32`, bounds `[-S,S]`, discount raw `S`, terminal raw payoff in
`{-S,0,S}`, and each continuation instant raw `-q_e`. The edge's stored F64
fee word is decoded as an exact nonnegative dyadic `f_e`; define
`q_e = RN_even(S f_e)`. Require `0 <= q_e <= S`, as the actual native API
requires every instant to be within the supplied utility bounds. Keep every
original fee word and certify this conversion independently in Python and Rust.

Accumulate `C=sum(q_e)` as an exact integer. It is neither
`RN_even(S * final_floating_charges)` nor a conversion of an averaged fee.
The fixed graphs have strict increasing tick and at most six continuation
edges. Therefore `C <= 6S` and every intermediate native multiply/add is well
within i128. Unit-discount multiplication is exact: `RN_even(S u/S)=u`.
No floating operation is used in Q32 recursion or cumulative cost.

## Path identity

For `L=-S`, `u <= S`, and nonnegative integers `a,b`,

`max(L, -a + max(L, -b + u)) = max(L, u-a-b)`.

Proof: if `u-b >= L`, substitute the inner value. Otherwise the left side is
`max(L,L-a)=L`, and `u-a-b <= u-b < L` gives the same right side. Since costs
are nonnegative and every suffix value is at most `S`, the upper projection
never changes a value. Induction yields, for every complete path,

`U_root_raw = max(-S, terminal_raw - C)`.

This is a special cost-only semigroup. It does not remove the previously
qualified counterexamples with positive instant reward or discount below one.
The native function requires 1..512 events. For a zero-edge terminal path the
qualification supplies one explicitly recorded zero-cost, unit-discount
identity event. This preserves utility and does not add a model action.

For the same represented terminal and real-valued stored fees, clipping is
1-Lipschitz, so replacing the fee words by their Q32 conversions changes each
path utility by at most `sum_e |q_e/S-f_e| <= n/(2S)`. This conversion bound
does not cover input-law error, unobserved market behavior, or different units.

## Terminal uncertainty is a distribution

Let `p_s` be the normalized-law conditional probability of the positive
endpoint given the complete native State. CALL has terminal payoff `+S` with
probability `p_s` and `-S` otherwise. PUT reverses these outcomes. STOP has
terminal payoff zero. The existing signed posterior reward is an expectation,
not a realized terminal payoff and cannot be clipped before expanding this law.

In real utility units define `h=max(-1,1-C/S)`, `l=-1`, and
`z=max(-1,-C/S)`. The terminal conditional values are

- STOP: `z`;
- CALL: `l+(h-l)p_s`;
- PUT: `h+(l-h)p_s`.

For `C <= 2S`, CALL is `(2-C/S)p_s-1`; for `C >= 2S` all actions and all
future nonnegative-cost policies have utility -1. Retaining the distribution
before clipping is essential even when the final result is this affine formula.

## Augmented-state Bellman calculation

Use `(s,C)` where `s` is the complete recorded native State, including full
successful history and exact charge-word identity. A continuation edge maps
`(s,C)` to `(s',C+q_e)` and has no immediate reward in this representation.
Only terminal actions deliver the terminal payoff above. Strict increasing
native tick makes the augmented graph finite and acyclic.

A frozen policy uses its recorded native action at `s` at every accumulated
cost. Recursively taking conditional expectations evaluates that fixed policy.
Taking the maximum across all legal actions gives the finite-DAG optimum in
the unrestricted augmented-policy class. Such a policy may depend on `C` and
need not be representable by the existing affine Q head or original features.
No weight-space global optimality follows from this reference calculation.

Statewise evaluations at `(s,0)` mean future utility with earlier costs reset.
They differ from comparing policies at the `(s,C)` reached by earlier events.
Both domains must be reported. The complete comparison domain is the closure
of every `(s,0)` under every recorded legal continuation, with exact cumulative
Q32 fees. Fixed root evaluation starts at `(native_root,0)`.

## Rigorous interval input law and arithmetic

The reader supplied outward F64 intervals for every normalized branch
probability and endpoint posterior. Decode each endpoint exactly, intersect
with `[0,1]`, and require each row's interval box to admit `sum p_i=1`.
The results are conditional on the original native law qualification and
source identity bound in the responses; this study does not independently
rebuild the physical encoder or authenticate a market law. No interval
midpoint is treated as the true probability.

For child intervals `[l_i,u_i]` and mass bounds `[a_i,b_i]`, an outward
expectation interval is obtained by minimizing `sum p_i l_i` and maximizing
`sum p_i u_i` on the box intersected with the unit simplex. Start at `a_i`
and allocate the remaining mass to ascending `l_i` for the lower bound, or
descending `u_i` for the upper bound. These small linear extrema are exact
Fraction calculations. No numerical tolerance or floating optimizer is used.
Ignoring cross-row correlations only enlarges the enclosure.

For Bellman optimal-value intervals take `max` of all action lower endpoints
and `max` of all action upper endpoints. Every fixed policy is in the action
class, so its optimality gap is nonnegative; intersection with `[0,+infinity)`
is justified only for this gap, never for arbitrary policy-gain intervals.

An independent fixed-policy calculation propagates the complete finite future
Q32 utility distribution, applying `u -> max(-S,u-q_e)` for each branch.
It maintains outward mass intervals for each raw utility atom. The expectation
using the unit-simplex constraints must intersect the augmented-state value
at `(s,0)` for every supplied policy and native state.

For pairwise policy differences, identical terminal actions cancel exactly;
distinct terminal actions use the shared affine posterior expression;
identical continuation actions propagate child differences with the shared
probability row. At different continuation/terminal actions independent value
subtraction is a valid outer enclosure. Intersecting two valid enclosures is
safe. A sign claim uses the exact rational endpoint, never an epsilon.

Positive root or mean gain is not all-state retention. All negative,
nonnegative, zero and indeterminate states are reported, with no adjustment to
the original owner guard, zero-cost declaration, or old rejection records.

## Native binding and scope

Enumerate every distinct stored-F64 fee sequence and realized terminal value
reachable under **all legal actions from every one of the 792 states**, not
only the four chosen root trajectories. A fixed structural census found 1269
signatures in IID and 1395 in OOD before any NDU values were calculated.
Deduplication across worlds is permitted only by exact fee-word sequence and
terminal value. Retain the mapping from every graph path to its signature.

A small adapter invokes the original unmodified
`codex_hepta_ndu::evaluate_recursive_utility` on every signature. Independently
check all output words, projection counts, input fee conversion, receipt digest
and `DENY_ALL`, then establish that each path equals the cost-only identity.
The native interface remains per-path; probability mixtures and augmented
Bellman evaluation are external exact research computations.

The exact library sources and build boundary are retained in
[the previous native qualification](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/41c27dc27b09b1088b835f14175aae7c93b0285e/qualification/wsp_ndu_path_composition_20261204).
In particular `recursive.rs` SHA-256 is
`8f5b71cbbc217d4b07a0d4797944eedf5d3c3bd3884cd6fbcb304a48318102fb`.
Synthetic event/outcome digests bind these calculations; they do not prove an
independently observed outcome. No training, feature extraction, model edit,
production admission or active-pointer action is part of this study.
