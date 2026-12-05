# Constructive cost-aware Bellman compilation on a fixed causal DAG

## The concrete object being compiled

The proposed execution is restricted to the first already published cost
conflict: TRAIN world ordinal 3 (`train_fit53_0003`), complete native State 6,
whose key SHA-256 is
`0d24fe274b9d64987b8befe3f3c2e55c2c39b504e013489f1daf2601047c0918`.
All legal continuation successors are retained. A read-only traversal of the
already qualified 312-state graph finds 62 reachable States, at ticks 2 to 6.
No new world, native forward, observation, gradient, fitted probability or
weight-search objective is introduced.

The graph is bound to the fixed reference packet
`776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`.
It is the normalized physical-table / TRAIN-fitted decoder reference already
qualified by the earlier reader. It is not an authenticated market law or a
population decoder. Complete native State, including its existing F64
`charges` word, is left unchanged. The new scalar `C` is the separate
nonnegative additional NDU cost. It is not substituted for `State.charges`.

The six action meanings are STOP, WAIT, READ, REPAIR, SUBMIT0 and SUBMIT1.
The objective has unit discount, nonnegative separately rounded Q32 edge
fees, terminal realized atoms -1, 0 and +1, and clipping to [-1,1] before
expectation. This is the declared cost-only research objective, with zero
one-time editing cost. It is not a general NDU optimizer.

## Why continuous piecewise linear functions are sufficient

Use normalized real cost units, so a native Q32 integer `c` means
`C = c / 2^32`. Along a fixed terminating path, let `F >= 0` be the exact
sum of future individually rounded fees and let `r` be its terminal atom.
For every C >= 0,

`clip(r - F - C, -1, 1) = -1 + max(r + 1 - F - C, 0)`.

The upper clip is inactive because r <= 1 and both costs are nonnegative.
For a fixed exact law and a cost-independent fixed policy, taking the path
expectation therefore gives a finite sum of hinges. It is convex,
nonincreasing, 1-Lipschitz, continuous piecewise linear (CPWL), and exactly
-1 for C >= 2.

For a cost-aware policy, solve the strict-tick DAG backward. A terminal
action has the same CPWL form. A continuation action uses a nonnegative
probability-weighted sum of shifted child values, `V(t,C+fee)`. Taking the
maximum over legal actions preserves convexity and finite CPWL structure
when the law is fixed exactly. Thus exact-law optimal Q and V have finite
ReLU representations. The maximization can create action-crossing knots
that are absent from all terminal clipping thresholds. Reusing only the
old fixed-policy suffix knots would be insufficient.

## The actual qualified interval law

The retained reader supplies endpoint intervals and branch intervals whose
endpoints are exact decoded F64 dyadics. Each branch row is restricted to

`P = { p : sum(p)=1, lo_j <= p_j <= hi_j }`.

These boxes enclose the same reference law, but row choices can be coupled
through its physical parameters. As in the independently checked finite
Bellman experiment, the compiler relaxes this coupling when taking lower
and upper bounds. It does not turn interval midpoints or independently
chosen vertices into a new claimed physical environment.

Define terminal lower/upper functions by the actual endpoint interval.
For every continuation action define

`Q_L(s,C,a) = min_{p in P(s,a)} sum_j p_j V_L(t_j,C+fee_j)`

`Q_U(s,C,a) = max_{p in P(s,a)} sum_j p_j V_U(t_j,C+fee_j)`.

Then `V_L = max_a Q_L` and `V_U = max_a Q_U`. The cost-aware lower policy
chooses the legal maximum Q_L, with the smallest native action index breaking
ties. Induction on tick proves, for every one consistent covered law,

`V_L(s,C) <= V_lower_policy(s,C) <= V_optimal(s,C) <= V_U(s,C)`.

All quantities range in [-1,1], are nonincreasing and 1-Lipschitz in C,
and equal -1 for C >= 2. A minimum of convex functions need not be convex;
therefore the lower interval envelope is not asserted to have nonnegative
hinge weights. It is nevertheless finite CPWL: there are finitely many
vertices in each box-simplex, all child functions are finite CPWL, and
finite weighted sums, minima and maxima preserve CPWL structure.

This interval construction gives a policy and an optimality enclosure for
the enriched observable class. It does not prove one neural policy exactly
optimal for the unknown common law. The uniform bound
`max_C (V_U - V_L)` bounds the lower policy's regret on the admitted state
domain; it is computed over the complete union of both curves' knots,
where the affine difference achieves its maxima. A wide result is retained.

## Exact construction without sampling costs

Every curve is stored as rational affine coefficients on a complete ordered
partition of [0,2], plus the exact constant tail -1. Adjacent pieces with
identical coefficients may be merged. No other approximation is allowed.

For a continuation, first shift all child breakpoints by the exact edge fee
and merge their partitions. On each common interval every child is affine.
Insert every strict interior intersection of every pair of child affine
lines. There are at most three branches in the pinned graph. Between these
intersections their ordering is fixed. Fill the residual probability mass
above the lower box bounds greedily in ascending child-value order for the
minimum and descending order for the maximum. The resulting allocation is
an exact feasible simplex vertex and gives an affine extremal expectation
throughout that interval. At an ordering tie either allocation has the same
value; the curve is continuous.

For V_L or V_U, merge all legal Q partitions and insert all pairwise action
line intersections inside each interval. Select the largest line on each
open subinterval. Exact endpoint equality ensures continuity. Action choice
at a knot is obtained from all legal Q values using the native tie rule,
not from an arbitrary neighboring segment's action label.

All intersections are exact rational divisions. Even when every input is
dyadic, an intersection need not be dyadic. The current Runtime's dyadic
`Exact` type is therefore not assumed to represent these new knots. A Rust
implementation needs an explicitly bounded rational type or a different
deep min/max circuit whose crossings remain implicit. This experiment
constructs a rational weight artifact; it does not silently round it to a
qualified F32/F64 checkpoint.

## Direct weight construction

Let f be any generated curve, with breakpoints
`0 = k_0 < k_1 < ... < k_m = 2`, slopes m_j on successive intervals,
and slope zero on the tail. Its value at 2 is -1. At each nonzero knot k,
write w_k for the right slope minus the left slope. Exact backward
integration gives

`f(C) = -1 + sum_k w_k ReLU(k - C)` for every C >= 0.

Weights may have either sign. Each w_k and each k is stored as a reduced
rational; no gradient fitting is needed to produce them. Both affine
coefficients and all interval boundaries are checked, so verification is
an identity on each interval rather than a finite test grid.

To form one network for the finite reachable state set, expose an exactly
one-hot authenticated State identity e together with C. For each distinct
state/knot pair use the hidden unit

`h_(s,k)(e,C) = ReLU(2 e_s - C + k - 2)`.

For the active state it equals ReLU(k-C); for every inactive state it is
zero because k <= 2 and C >= 0. Thus a single hidden layer with these sparse
weights and fourteen output channels (six lower Q, six upper Q, lower V,
upper V), each with bias -1, represents every admitted legal curve exactly.
An authenticated state-specific legality mask is mandatory for action
selection; omitted illegal channels have no policy meaning. Each state key
and graph/world identity is bound explicitly. Unknown states and malformed
one-hot inputs are rejected, not mapped to an arbitrary neighbor.

This construction addresses the missing cost observation with an enriched
state-and-cost network. It is not a 147-word edit, an 85-to-48 encoder
equivalence, a claim that adding C alone to the old hidden layer suffices,
or a compressed representation for unseen schedules. Its parameter count
and state lookup cost are measured rather than hidden.

## Numerical and execution boundaries

The theorem and first artifact use exact rationals. Serialization to ordinary
floating-point weights requires a separate specified arithmetic/error proof,
strict action-gap validation, tie handling, and owner profile. None is
inherited from T61 or the existing C-independent all-cost owner. Computing
the exact rational ReLU identity is recorded separately from original-model
forward calls, which remain zero.

The single execution is bounded by a state, curve, total segment, rational
bit, operation, CPU, wall, memory and output budget. A cap or missing input
produces an incomplete/inconclusive result with all partial evidence. It
does not truncate the cost domain, omit legal successors, choose a second
state, or claim an all-C certificate for a sampled grid.
