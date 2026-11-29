# Shared Q147 reachability of one fixed-B optimal policy cell

Status: core and proposed protocol only. No actual head, optimizer or model run.
The completed negative fresh confirmation is unchanged.

## What attainment proves

For each old GEN graph, let pi_B be the previously saved, lowest-index Bellman
policy for U_B. Follow its positive-weight edges from the initial node.
This Boolean support equals strictly positive exact occupancy; it does not
drop paths whose floating-point probability product would underflow.

If a serialized candidate agrees with pi_B on this support, induction over
the nonnegative finite DAG gives identical occupancy and initial value U_B.
Its actions elsewhere may differ. Therefore a shared Q147 candidate that
passes this check on all32 graphs, preserves B49 and the original ball,
attains the per-graph upper bound of the entire fixed-B ball-constrained
family. It also maximizes every nonnegative weighted sum of those32 initial
values. It need not be optimal at unreachable states, for a joint196 edit,
on new schedules, or under an external market law.

The fixed policy and its support are only a sufficient target. Another
optimal tie-policy, another support, or an initially equivalent policy may
attain the same value. Infeasibility of this one cell cannot exclude them.

## Original radius and represented coordinates

The pinned original [radius implementation][radius] checks
4 sum(delta_196^2) <= sum(parent_Q147^2) using exact F64 dyadics.
B protection makes delta_B=0. Thus R=.5||Q0||_2, and
R_l1=.5||Q0||_1 is a conservative upper bound, not a changed radius.
The variable delta is the exact difference between final stored F64 words
and original words. An unrounded solver vector is not that difference.

## Uniform error enclosure for the actual continuation score

The pinned [readout][readout] materializes49 F64 products then reduces their
last axis with NumPy sum. In [NumPy2.3.5 pairwise][numpy-pairwise], n49 uses
40 accumulator adds, seven tree adds and one tail add. Its [dispatch loop][numpy-dispatch]
adds the reduced value into the output accumulator once more:49 products
and at most49 additions,98 rounded operations. A scalar reduction also has
at most49 additions. This is not a BLAS-dot claim.

Assume the bound dtype/layout/operation contract, round-to-nearest, gradual
underflow, finite source words, and no intermediate overflow. Let
u=2^-53, eta=2^-1074, gamma=98u/(1-98u). For each Q row and hidden row h,

    T_a = sum_i |Q0_ai h_i| + R_l1 sum_i |h_i|
    epsilon_a = gamma T_a + 98 eta/(1-98u).

Cauchy-Schwarz and ||delta_a||_2 <= R give the stated T_a bound throughout
the original ball. In a rounded product/sum graph, each exact product
acquires at most98 factors(1+d), |d|<=u. Each of at most98 absolute
underflow errors is at most eta and has amplification at most1/(1-98u).
This gives the enclosure. The core refuses unless T_a+epsilon_a is below
the largest finite F64, which bounds every intermediate absolute value.
All bounds and anchor dots use Fraction; no empirical error maximum is used.
This is a conditional arithmetic certificate, not a proof of an arbitrary
binary or changed runtime. Numeric-mode/source qualification remains required.

Fixed terminal errors are zero relative to the same cached actual outputs:
B/H, source and numerical execution must be unchanged. They are not zero
relative to a hypothetical exact sigmoid. No mathematical posterior is substituted.

## Inner and outer halfspaces

Let l_a be the exact Q dot, or the actual fixed terminal score. For target i
and rival a, A delta is the change of l_i-l_a, with A made from ±h.
An actual F64 winner necessarily satisfies the closed outer inequality

    A delta >= -(l0_i-l0_a) - epsilon_i - epsilon_a.

Closing the strict case is a sound relaxation. Round its RHS toward minus
infinity. The sufficient inner inequality instead adds both error bounds,
and adds the original1e-8 margin when rival a has a lower index than i.
Round this RHS toward plus infinity. Fixed/fixed comparisons are checked
by their exact original score order and removed. All mutable rows contain
a bias coefficient±1. An empty system means delta0 and zero solver calls.

Reuse the bounded active-set minimum-norm solver independently on each
recorded system; its floating-point KKT output alone proves neither policy
feasibility nor infeasibility. For outer lambda>=0 an exact dual lower bound
lambda^T b - .5||A^T lambda||^2 > ||Q0||_2^2/8 excludes this specified cell
within the original ball, conditional on the arithmetic premises. Failure
of the inner margin, a solver cap or a small residual is not that certificate.

Only a saved and reread head, exact radius, unchanged B, actual F64 argmax
on the fixed support and independent exact initial-value equality to U_B
can establish attainment. No new candidate has yet undergone those checks.

[radius]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/vendor/data_contract.py
[readout]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/vendor/value_graph.py
[numpy-pairwise]: https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/src/umath/loops_utils.h.src
[numpy-dispatch]: https://github.com/numpy/numpy/blob/v2.3.5/numpy/_core/src/umath/loops_arithm_fp.dispatch.c.src
