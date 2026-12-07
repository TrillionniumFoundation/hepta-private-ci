# Finite cost-aware envelopes and ReLU construction

## Contract

Let a finite directed acyclic decision graph have a strict topological order.
A terminal outcome has reward in `{-1, 0, 1}`. Every edge has a nonnegative fee.
Additional cost `C` is an independent nonnegative input: it does not change the
graph, legal actions, observations, or transition probabilities. A path with
future total fee `F` receives `clip(r - C - F, -1, 1)`.

At each branching action, probabilities belong to a nonempty intersection of
coordinate intervals with the probability simplex. The generic implementation
supports one to three branches. Terminal event probabilities also lie in
specified nonempty intervals. All inputs and intermediate retained parameters
in this construction are exact rational numbers.

The graph's uncertainty description must be respected. Local interval
minimization and maximization give sound envelopes; without an additional
rectangularity argument they are not asserted to equal an optimum under one
globally coupled uncertain law.

## Piecewise-linear closure

A fixed terminal decision has a continuous piecewise-affine cost curve with
slopes between -1 and 0. Every path is saturated at -1 for `C >= 2`. Shifting a
child curve by a fixed nonnegative fee preserves these properties.

Consider a common interval between consecutive child-curve knots. Each child
curve is affine there. Insert every pairwise affine intersection inside that
interval. The ordering of all child values is then fixed on each refined open
cell and verified at both endpoints.

For a probability box intersected with a simplex, start at each lower mass
bound and allocate the remaining mass in value order, up to each upper bound.
This gives a minimum expectation when filling smallest values first and a
maximum when filling largest values first. An exchange argument proves the
claim: transferring feasible mass from a larger value to a smaller one cannot
increase the objective. Because the value ordering is fixed throughout a cell,
the same feasible allocation gives an affine expectation over the entire cell.

Action maximization uses the same common partition and all pairwise action
intersections. Its selected affine expression dominates every other expression
on both endpoints, hence throughout the cell. Strict acyclicity allows these
operations to be applied in reverse topological order. Exact tie decisions are
recorded at every constructed boundary; merging equal open-cell action labels
does not discard boundary ties.

Minima, maxima, shifts, and feasible probability mixtures preserve continuity,
monotonicity, and the Lipschitz bound. A resource cap may stop construction with
an inconclusive result. It must never truncate a curve while claiming complete
cost-domain coverage.

## Exact hinge representation

Let a resulting continuous curve have successive slopes `m_j` and right
endpoints `k_j`, and let its tail slope be zero and tail value be -1. Then

\[
f(C)=-1+\sum_j (m_{j+1}-m_j)\operatorname{ReLU}(k_j-C).
\]

For each open partition cell, the active terms have exactly the original
intercept and slope. Continuity extends equality to all boundaries, and every
hinge vanishes on the saturated tail. Hinge coefficients may have either sign;
convexity is not assumed.

With an exact one-hot state input `e_s`, one shared hidden layer can isolate
state-specific hinges using

\[
\operatorname{ReLU}(2e_s-C+k_j-2),\qquad 0<k_j\le2.
\]

The expression equals `ReLU(k_j-C)` for the selected state and is zero for every
nonselected state when `C >= 0`. Separate output channels can encode each
action's lower and upper value curves. The result is a constructive rational
weight assignment for this enriched architecture.

## What this theorem does not establish

It does not show that an existing frozen representation or affine readout can
express the same policy. It does not certify rounded floating-point weights,
an input-authentication mechanism, accumulated floating-point cost, an online
transaction, unseen environments, positive net benefit after editing costs, or
global weight optimality. Those require separate contracts and evidence.
