# Conditional global value bounds for shared Q147 edits

## Scope and purpose

This is a pure exact proof-replay component for a supplied fixed-B finite-DAG
family. It executes no model, optimizer, candidate, cloud job or parameter write.
It is separate from the frozen first policy-cell experiment. Its role is to
retain a complete upper-bound frontier after individual policy cells have been
excluded, including when optimal actions are tied.

The supplied graph, hidden rows, terminal score words, parent Q and objective
weights require independent source authentication. No public caller hash creates
ownership. The serialized snapshot does not grant distributed resume authority,
a new scientific attempt budget, or production adoption.

## Family and numerical premises

There are at most 32 supplied worlds and 20,000 states in the whole family.
Each graph follows the existing six-tick validator. Stored nonnegative edge
weights and costs are used exactly, without renormalizing their rounded sums.
Every node has at least one legal fixed terminal action among 0/4/5.

The three mutable score rows share the original 147 coordinates. The parent is
Q0 and the final represented displacement is delta = Qfinal - Q0 in exact real
arithmetic on the stored F64 words. The original ball is

    ||delta||^2 <= ||Q0||^2 / 4.

The frozen B and zero score choose one legal terminal winner by the original
lowest-index tie rule. A policy can choose any legal continuation action or that
fixed winner. Its utility comes from the graph payoff and edge costs; the B score
is never substituted for a payoff.

The imported policy-cell enclosure assumes the declared 49-product binary64,
round-to-nearest, gradual-underflow computation and its finite-intermediate
premise. It bounds every final represented head in this ball. This module does
not attest those premises, H reconstruction, B-word provenance, executable
identity or cross-host parity. The separate optional FTZ/DAZ extension is not
silently substituted.

## A disjoint covering partition

A prefix fixes actions at some positively reachable nodes of positive-weight
worlds. Expansion selects the first unassigned reachable node in original world
and topological order. Reachability follows every strictly positive stored edge
of an already fixed continuation action. It never thresholds an occupancy
product and ignores zero edges.

Every policy extending the prefix reaches this open node. Branching on *every*
allowed action therefore gives a disjoint, exhaustive partition of that policy
set. This includes suboptimal actions and all optimal ties. Unreachable actions
remain free. Zero-objective worlds are omitted from the branching while their
original indices are preserved.

Starting from the empty prefix, induction proves that all pending prefixes cover
every deterministic policy in the family exactly once. A complete support leaf
is still pending until its neural feasibility is resolved. Finishing expansion
alone proves neither existence of a shared weight vector for a leaf nor global
neural optimality.

## Restricted Bellman upper bounds

For a prefix P, let A_P(s) contain its fixed action at assigned states and every
allowed action elsewhere. Work backwards through the original graph:

    U_P(s) = max over a in A_P(s) of Q_P(s,a)
    Q_P(s,a) = terminal_payoff(s,a), for terminal a
    Q_P(s,a) = sum p * (U_P(after) - fee), otherwise.

Every compatible deterministic policy has value at most U_P at every state.
This follows by backwards induction using nonnegative edge weights; exactly
unit row mass is unnecessary. Positive objective weights preserve the inequality:

    J(delta) <= sum_w alpha_w U_P,w(initial_w) = B(P).

Child prefixes restrict action choices, so their bounds cannot exceed the
parent bound. If F is the surviving covering frontier, the shared weight family
satisfies J(delta) <= max_{P in F} B(P). The code checks monotonicity exactly.

The objective is the declared weighted sum of initial stored-graph values.
Worst-world retention, future-source generalization and live market utility are
not added implicitly. A separate deployment gate may impose stricter conditions.

## Exact exclusions from internally derived rows

A witness contains only a pending prefix, original world/node/rival identities,
and positive rational multipliers. It cannot provide A, b, winners, or an
authority flag. Winners come from the pending prefix; rival legality comes from
the original mask. Hidden rows, frozen terminal words, parent anchors and the
uniform numerical enclosure reconstruct every required outer halfspace.

For each comparison, the actual final F64 winner necessarily satisfies

    a_i^T delta >= b_i,

where b_i is rounded down from the exact center minus the two score error bounds.
Fixed-terminal-only comparisons are already decided and cannot appear in a
witness. Relaxing strict tie inequalities is safe for a necessary outer bound;
it may make a genuine impossibility harder to prove.

For any lambda_i >= 0, weak duality gives

    (1/2)||delta||^2 >= lambda^T b - (1/2)||A^T lambda||^2 = D(lambda).

All operations in D are exact rational operations. No KKT condition, convergence
claim or optimal multiplier is required. If D > ||Q0||^2/8, the entire prefix is
impossible within the original ball and can be removed. Rows from different
worlds accumulate into the *same* 147-vector before its norm is taken. Separate
per-world norms would lose the essential shared-weight coupling.

The cut excludes only its prefix, irrespective of whether that prefix was
Bellman optimal. The global claim follows from the retained complete union of
all other prefixes, not from a unique-optimum assumption. The original ball
contains Q0, so eliminating its final surviving prefix would contradict the
premises; the implementation refuses that state.

## Caps, interruption and replay

A child bound is computed before replacing its parent prefix. A controlled budget
exception or checked arithmetic/size failure before commit retains the entire old
covering state. Partial exact work is charged in the caller's work dictionary.
Normal caps retain every pending node.

Limits bind the total expansion count, pending entries, events, and snapshot
record bytes. Computed Bellman values, weighted totals and witness arithmetic
must keep numerator/denominator within 8192 bits; oversized exact arithmetic is
rejected before serialization. Record accounting reserves 64 KiB for fixed fields
and separators, and independently checks the complete candidate snapshot UTF-8
bytes before commit. Replaying a snapshot rechecks its input/method/cap identity,
redoes every expansion and exact
cut, and requires byte-canonical agreement with the complete claimed frontier.
Dropping a pending node, changing a proof or refreshing a cap is rejected.

Entries, events, record bytes and expansion count are prepared together and then
committed by one state-reference replacement. The controlled exception guarantee
does not assert recovery from arbitrary asynchronous signals, interpreter failure,
or a killed process. It is not a filesystem transaction. An owner must save the
complete snapshot atomically, authenticate the retained
inputs and reconcile any uncertain job before using it. Replaying proof algebra
costs work and grants no permission to repeat a failed numerical experiment.

## What this can contribute to NDU

With a separately authenticated deployed incumbent of value L and the conditional
frontier bound U, the remaining improvement in this finite objective is at most
U-L. If every further admissible action incurs at least c in the *same utility
units*, U-L <= c is a sufficient bound against positive net benefit from that
action. Sunk computation is not charged again. CPU seconds cannot be subtracted
from model utility without an explicit conversion and objective.

The present component supplies U. It supplies neither an authenticated L nor
that cost conversion, an optimal compute-allocation policy, or a live adoption
decision. Eleven exhaustive/synthetic controls verify the coverage, exact bounds,
joint cuts, interruption, arithmetic growth, complete bytes and replay semantics. Actual checkpoint application
and native integration remain separate gates.
