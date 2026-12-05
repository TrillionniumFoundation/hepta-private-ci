# Cost-aware Bellman curves compiled to an exact ReLU network

This qualification constructs an exact rational ReLU network for one fixed,
already exposed TRAIN state and its **complete 62-state legal successor
closure**. An independent checker verifies the Bellman equations and network
identities over **every real additional cost C >= 0**. It uses existing graph
evidence; there is no new original-model forward, gradient step, LP, or sample.

This is a constructive result for a **new full-State-plus-cost architecture**.
It does not edit the original 147 Q-head coordinates or qualify an F64 model,
an original 85/48/4 network replacement, a production controller, or a new
distribution. These boundaries are part of the frozen records.

## Actual result

| Item | Retained result |
|---|---:|
| Original graph | `train_fit53_0003`, 312 native States |
| Fixed starting State | Native index 6, tick 2 |
| Complete legal successor closure | 62 States |
| New inputs | 62 authenticated State indicators and one additional cost |
| ReLU hidden units | 194 |
| Outputs | Six lower Q, six upper Q, lower V and upper V |
| Nonzero hidden / output weights | 388 / 602 |
| Hidden / output bias entries | 194 / 14 |
| Dense parameter count if materialized | 15,146 |
| Negative output weights | 0 in this artifact; the format supports signs |
| Retained affine segments | 798; at most 3 in any one curve |
| Largest retained rational | 302 bits |
| Exact construction | 62/62, 0.186680332 seconds wall |
| Independent certificate | 49,157 checks, 2,067 whole affine cells |
| Independent checking time | 0.099311083 seconds wall |
| Existing finite-cost points matched exactly | 436 |
| Target uniform oracle-envelope width | Approximately 3.04722619628e-12 |
| Maximum width over the closure | Approximately 3.25682624128e-12 |

The exact fractions, timings, resource observations and flags are in the
[construction result](retained/producer/output/RESULT.json) and the
[independent result](retained/independent/output/RESULT.json). Construction and
checking were separate durable process executions. The numerical times above
do not include source development, review, transport, or publication.

## Why this addresses a real representation limitation

The starting State was fixed before construction from an existing TRAIN
certificate: its uniquely best action changes from WAIT at zero extra cost to
SUBMIT0 at an already retained positive cost. A policy that cannot observe
extra cost has to emit the same action at those two inputs. Tuning that
policy's unchanged inputs cannot make it implement both decisions.

The compiled lower policy waits below the exact rational threshold displayed
in [TARGET_COST_POLICY.json](retained/producer/output/TARGET_COST_POLICY.json),
approximately **0.12202303673730984**, then uses SUBMIT0 until saturation. The
threshold itself follows the canonical smallest-action tie rule. All 12
independently reconstructed action intersections and curve boundaries are
retained, even though there are only two open action intervals. At C >= 2 all
action values are -1, so the canonical tail action is STOP.

This establishes a finite constructive route around the documented cost
alias. It does not show that adding a scalar to the old hidden representation
is sufficient: this artifact authenticates the entire native State and uses
its one-hot identity. Unknown States must be rejected. It covers this complete
successor closure, not all 29,215 TRAIN States or an unseen schedule.

## Construction and proof

The [frozen theorem](retained/producer/THEOREM.md) and
[source](retained/producer/cpwl.py) use exact fractions. At each increasing-tick
State, a continuation shifts its child's curves by the exact Q32 fee. The
compiler partitions at all child knots and branch-value intersections, then
computes the minimum or maximum expectation over the probability box-simplex.
It also partitions at action intersections before taking the Bellman maximum.

The lower and upper curves are conservative for every fixed reference law
covered by the stored intervals. The lower-policy value is at least L and the
optimal value is at most U. Thus U-L bounds this policy's regret on this
enriched finite domain. The interval choices used for an envelope need not be
jointly attained by one global law; the result does not assert that they are.

For a curve with a -1 tail, the representation is

`f(C) = -1 + sum_k (right_slope-left_slope) * ReLU(k-C)`.

The State gate is `ReLU(2*e_s-C+k-2)`. Since k <= 2, every inactive State unit
vanishes. The general construction permits signed output weights because an
interval lower envelope need not be convex. The actual retained artifact has
zero negative output weights; no negative-weight benefit is claimed here.

The [independent checker](retained/independent/check.py) was frozen before its
author read the new result. It imports neither compiler nor graph parser. It
enumerates every vertex of each small box-simplex and proves equality to one
admissible affine line plus dominance over every other line on both endpoints
of each entire interval. It separately proves all network coefficient
identities and the complete policy tie rule. It also rebuilds the complete
original 312-State graph, fee and score digests and checks the 436 old points.
These checks are proof over intervals, not a grid of sampled costs.

## Reproduce the published mathematical certificate

Run from this directory:

```sh
python3 -B verify_bundle.py
```

The verifier first checks every published file against `MANIFEST.json`. It
then checks the complete 62-State Bellman/curve/network certificate using the
published independent affine kernel, without invoking the compiler or model.
This portable replay is explicitly a reuse of that independent method, not a
third independently developed proof. Its derivation and scope are in
[PORTABLE_PLAN.json](PORTABLE_PLAN.json) and
[PORTABLE_DERIVATION.patch](PORTABLE_DERIVATION.patch).

The portable check authenticates the published graph slice; it does **not**
fetch the larger original request/response or repeat their complete 312-State
provenance check and old finite certificate. Those raw files remain pinned by
the original plan and were consumed by the retained independent execution.
To repeat that stronger source audit, supply those exact original files at
the paths in the frozen producer plan and invoke the retained independent
checker with its explicit source and checker hashes. Do not substitute a
mock graph or different environment.

## Identities and remaining limits

The producer plan is
`932fa99b877d69a0b771241f7a7e67e6065e9b00b2fbadfa5adfbe6abfc956c3`.
Its result is
`ae689ef5fbaaef9c378bbe7687ace519c0767ee713c67d34bae86938ea2eb511`.
The rational network is
`c8528658a4738617eac2d527bcd336e5d05d147d52bae151803bcd4cd9645853`.
The independent result is
`6eecd050705ecbe056977f261600f88054b03d420ea9b7a98672e84f069ccc94`.

The normalized reference physics and TRAIN-fitted decoder are unchanged;
market authenticity and a population decoder are not established. The cost
coordinate is additional cost, distinct from the already present
`State.charges`. The objective uses unit discount and clipped realized reward
with separately rounded Q32 fees and fixed-deadline endpoint dynamics. This
does not introduce general First-Passage or Reset semantics. No positive
parameter-edit cost is paid in
this construction. A new F64 executor requires a new rounding-error proof,
explicit input semantics and conservative action comparison. In particular,
the non-dyadic switching knot cannot be inserted into existing dyadic Runtime
arithmetic while claiming exact equivalence.

The 85 original files are retained unchanged. See
[provenance and resource boundaries](PROVENANCE_AND_LIMITS.md) for the complete
execution chain and the distinction between exact rational construction,
floating execution, original-model quality and deployment.
