# Finite common-alpha event sweep over the original four rays

## Scope and evidence reuse

This refinement consumes the completed common-alpha rival windows. It does not
load standalone hidden/model files, semantically decode parameter arrays,
construct a model, evaluate a head, draw worlds, fit a target, or change any
parameter. Whole old ray-frame CRC authentication can read opaque embedded
payload bytes, so this is not a claim of zero raw weight-archive bytes read.
The original20 intervals and the original best
candidate remain fixed. Sixteen intervals already have an authenticated upper
bound no larger than the original witness. The other four intervals contain
315,991,315,958 event cells respectively. They are all processed, in increasing
binary64 key order, without outcome-dependent selection or termination.

The input candidate windows remain necessary rather than sufficient. Their
soundness is conditional on the previously pinned literal49 binary64 scoring,
round-to-nearest and gradual-underflow premises. This stage does not strengthen
those numerical premises by assertion.

## Finite partition theorem

Write k for the nonnegative binary64 bit key of alpha in [0,1]. For every state s
and action a the predecessor stage supplies either an empty set or one inclusive
integer window [l_sa,h_sa]. For every actual greedy policy at every k in the
parent interval, its selected action belongs to the corresponding window.

Form the sorted unique event set from the parent's lower key, one past its upper
key, and every nonempty window's lower key and one past its upper key. Adjacent
events e_i<e_(i+1) define the nonempty cell [e_i,e_(i+1)-1]. For any state/action,
membership in its inclusive window is constant on this cell. Therefore one mask
M_i(s,a) describes all possible actions for every k in that cell, simultaneously
across every state and every world. No approximation of alpha or traversal of all
binary64 values is needed. Half-open event arithmetic is exact integer arithmetic;
the maximum upper+1 fits signed64 for alpha<=1.

Let U_i be the original ordered Bellman upper evaluated with M_i. Its components
are upper bounds for the actual policy values on the cell, under the same finite
ordered-arithmetic monotonicity premises as the prior proof. Averaging the32
saved initial binary64 words as exact rational numbers gives a valid upper on
the same original objective. It is safe to intersect this value with the
authenticated parent upper. This couples the necessary action feasibility across
all states at one alpha; different ambiguous actions inside one tiny cell remain
relaxed. A nonempty mask does not by itself establish one shared-head policy.

## Reusing original arithmetic with incremental propagation

The predecessor artifact supplies a complete value array for its parent mask.
Every event changes a finite set of mask rows. Apply all changes simultaneously.
Process changed nodes in reverse topological priority. Recompute a node by
calling the unchanged original ordered_dp.action_value on every newly allowed
action and applying the same maximum with the same lowest-index tie order. If
the resulting full binary64 word differs, schedule all legal positive-probability
predecessors; otherwise no predecessor can observe any difference. Signed zero
is compared by its word, not numeric equality. All edges with nonzero probability
must point to a later topological rank, probabilities must be finite and
nonnegative, and the graph/order/mask/value premises are checked explicitly.

Induction in reverse topological order proves equality, word for word, with a
fresh invocation of the original full upper on the new mask. Any changed
successor is processed before its predecessor; unchanged successor words imply
identical operations in original edge order. A node that becomes pending by more
than one path is deduplicated. Since all dependency edges go to later ranks, no
processed node can be invalidated later in the same event. Mask changes may both
add and remove actions; no between-cell monotonicity is assumed. Only the subset
relation to the fixed parent mask is used for an upper-bound guard.

The incremental kernel accepts authenticated parent values as a premise. Its
manufactured controls compare with the original full upper, but actual original
worlds are not replayed just to recreate already authenticated parent values.
The journal records all resulting value-word changes, allowing complete state
reconstruction without a second numerical DP.

## Whole cover, lower bound, and claims

Every completed event cell is retained with its exact integer endpoints, changed
mask rows, complete changed value words, all32 initial value words, exact mean,
intersected upper, and counters. A length/SHA-framed compressed JSON journal is
flushed and synchronized after every cell. A failure preserves all completed
cells; uncovered keys keep their parent bound and no complete-sweep claim is
made. There are no automatic scientific retries.

The final four-ray upper is the maximum of all completed cell uppers and the16
unchanged dominated parent uppers. It is checked against every authenticated old
candidate whose key belongs to a cell. The old best candidate remains a lower
bound. Equality would establish optimality only on these four original rays and
these32 historical worlds, conditional on the numerical premises. A positive
gap remains a blocker. This is never a proof of unrestricted147-dimensional or
full-model optimality, fresh generalization, or trading profitability.

A high cell bound does not authorize adoption. A subsequent candidate study
would have to freeze its selection rule, construct and serialize the exact
represented head, verify the original norm/protected-field constraints, and run
the original scorer and evaluator. Such candidates cannot be added to the
already-running frozen8192-world four-arm experiment.
