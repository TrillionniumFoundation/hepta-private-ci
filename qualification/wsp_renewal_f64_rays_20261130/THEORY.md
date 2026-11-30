# Direct task-value search on four already frozen Q147 rays

## Status and the question being tested

This is a conditional mathematical/numerical component with manufactured controls.
No original model, hidden cache, graph, candidate, new world, entropy source or
provider is opened by this qualification. There is no actual-study adapter or
permission to run one. Every result keeps source/numerical/serialization authority
false. The four endpoint identities will come from the completed five-arm
calibration experiment, not from an additional fitting run.

The completed comparison in [PR7656](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7656)
showed that both numerical direct solvers reduced their own quadratic loss more
than the paired128-step methods, but every edited arm had lower mean utility than
KEEP on every original parent. That establishes a mismatch between that fitted
loss and the deployed decision objective on those historical graphs. It does not
establish that better heads are absent.

The next candidate-generation objective is therefore a task value:

    J(q) = (1/32) sum_w Fraction(V_F64,w(q, initial_w)).

Here V_F64 is the original, ordered binary64 continuation-fee/terminal-payoff
recurrence. The aggregation is the exact mean of those observed value words,
matching the completed calibration report's arithmetic definition. It is not a
teacher-score loss, an old-occupancy surrogate or an exact-real Bellman value.
The original NumPy mean/worst-world acceptance calculation remains a separate
required final check. Optimizing J does not imply that its maximizer passes that
retention gate; an improving mean can coexist with harmed worlds.

The main search has **no advantage-sign filter**. Negative reached advantages may
be compensated by larger positive contributions. The full exact PDI and all
negative outcomes are reported. The original incumbent is included, and a tie in
J retains the earlier incumbent. There is no claim about another shared147 head
outside the four rays, about the196-coordinate family, or about fresh worlds.

## What already exists and is reused

The audited sources are pinned in `SOURCE.json`; absence elsewhere is not claimed.

* The earlier Safe-Q implementation computes incumbent values and advantages,
  protects against every negative-advantage action, forces one positive target,
  and preserves a positive old path. V2 adds a gain threshold; V3 changes its
  numerical projection solver. These are already implemented ideas, not new
  contributions here.
* The earlier RPI proposal states the exact finite-DAG performance-difference
  identity and correctly warns about newly reached states and old-occupancy
  weighting. This component reuses that argument.
* [PR7448](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7448)
  implements an exact stored-DAG all-action policy-prefix frontier with necessary
  shared-ball exclusions. It is not an ordered-F64 value frontier and did not
  apply that frontier to these four new endpoint directions.
* The single-bias and later single-leaf event methods have a monotone one-leaf
  score path. A multi-coordinate head ray does not inherit that premise. Earlier
  finite scale/bias grids are also not exhaustive ray certificates.
* The aligned target construction was already written in the transfer-limit
  theory as m_B + kappa*(Q*_B-r_B). Its use does not turn squared-error fitting
  into direct task-value optimization.

The new difference is an inclusive binary64 parameter cover, a bound on possible
actual argmax actions through the original49-word reduction tree, and an upper
bound computed with the original ordered-F64 value operations. The prototype
searches that objective directly and retains unresolved intervals after a cap.

## The incumbent advantage theorem, and its proper scope

Fix a finite DAG with the actual stored nonnegative branch weights and edge fees.
Let pi0 be the original policy, V0 its exact rational value on that DAG, and

    A0(s,a) = terminal_reward(s,a) - V0(s),                     for terminal a;
    A0(s,a) = sum_(p,s',fee) p*(V0(s')-fee) - V0(s),           otherwise.

For any deterministic policy pi, reverse substitution gives the exact identity

    V_pi(initial) - V0(initial) = sum_s d_pi(s)*A0(s,pi(s)).

No row is renormalized. Acyclicity, finite expressions and nonnegative edge
weights suffice; a contraction or exactly unit row mass is unnecessary.

Thus A0>=0 for all chosen actions is sufficient for every-state improvement.
For initial-state improvement it suffices on the candidate's positive support.
That support must be the Boolean closure of strictly positive edges from the
initial state, not a thresholded or underflowed F64 occupancy array. Strict
improvement needs a strictly positive contribution on that support. Old
occupancy is generally the wrong weight after several actions change.

These conditions are sufficient, not necessary. The manufactured compensation
control has old initial value .25 and new value .8. One reached action has
negative advantage while the complete PDI is positive. The main ray search must
keep it. A separate control gives an old-occupancy surrogate +.5 while the true
candidate difference is -1.5, because the candidate reaches a harmful node.

An optional future safe-filter ablation would need its own explicitly named
family. If a safe action set is empty at an unreachable node, that alone cannot
exclude the initial-state-safe family. A correct relaxed safe bound would use
reverse viability: an allowed continuation needs viable successors for every
strictly positive edge; zero edges do not propagate a refusal. Only failure of
initial viability excludes that interval. **That ablation is not the main search
and is not implemented or silently enabled here.**

## A separate policy-improvement fact for the original F64 operations

The original `value_graph.evaluate` starts each continuation total at +0, skips
zero-probability edges, and for each remaining edge performs, in stored order:

    difference = float(value[after]) - fee
    product = probability * difference
    total = total + product

Under the same finite binary64 operations, no NaN, no overflow and nonnegative
probability words, this action operator is nondecreasing in every successor
value. RN subtraction of a constant is monotone; multiplication by p>=0 is
monotone; each ordered addition is monotone. Their composition is monotone.
The same argument applies to numerical order when a result is signed zero.

Let v0 be the complete original F64 value array and F_a the above operator (or
the stored terminal word). If F_pi(s)(v0)>=v0(s) on the candidate's positive
support, reverse induction proves v_pi(initial)>=v0(initial). All-state
inequalities give the corresponding all-state conclusion. This is an additional
sufficient check, not an F64 performance-difference equality. The exact PDI is
still evaluated separately.

Exact A0>=0 alone does not prove this F64 inequality. A control changes only edge
order in a three-branch example. Both exact values are2^-55, but the original
ordered recurrence gives2^-55 for one order and0 for the other. Both statements
can be true because the F64 recurrence is not exact linear arithmetic.

`ordered_dp.prepare` replays every incumbent F64 value word, computes exact old
values/one-step values, and records the intersection of those two sufficient
action sets. Those sets are diagnostics only. The main interval and point code
does not use them to reject an action.

## Precisely defined parameter family and the original ball

For each of the four already frozen endpoints q1 and the original parent q0,
the parameter t ranges over the finite nonnegative binary64 words in [0,1].
Positive zero is the unique parameter zero. For each of the147 Q words:

    q_i(t) = RN_even((1-t)*exact(q0_i) + t*exact(q1_i)).

The affine expression is evaluated rationally, then rounded once. The endpoint
cases return the original complete word arrays verbatim, including signed zero.
An exact interior zero is represented as +0; a nonzero negative expression that
underflows to zero must give -0. The implementation checks nearest rounding,
ties-to-even and underflow sign. B49 remains bit-identical throughout.

Every represented coordinate lies numerically between its two endpoint words.
Because q0 is the center of the original ball, not merely another point in it,

    |q_i(t)-q0_i| <= |q1_i-q0_i|,
    sum_i exact(q_i(t)-q0_i)^2 <= sum_i exact(q1_i-q0_i)^2 <= ||Q0||^2/4.

This proves inclusion of these four segments in the original ball after rounding.
It does not prove a general rounded-convexity theorem for arbitrary two points,
permit extrapolation t>1, or change the radius. A future actual adapter must
still verify the exact represented radius and all protected bytes after full
model serialization; that check authenticates the implementation path.

Each individual head coordinate is numerically monotone in t. The score need
not be monotone because differently signed contributions can cancel and round
at different locations. The control with Q words (1,0)->(1.25,-.25) and the two
corresponding hidden coordinates1 has constant real logit1. At t=0,
3*2^-53 and5*2^-53 the actual49-tree score is respectively1,1-2^-53 and1.
Against fixed terminal score1, its lower-index continuation wins, loses, then
wins. An ideal real logit root or a binary search that assumes one switch would
be unsound. This is why the implementation uses enclosures and a covering
interval tree instead of treating real roots as exact events.

## Score boxes with the source49 reduction tree

For an inclusive parameter interval [lo,hi], coordinate monotonicity gives the
147-word endpoint box exactly. For a fixed hidden coordinate h_i>=0 the product
lower endpoint uses the lower q word; for h_i<0 it uses the upper q word. The
opposite choices give the product upper endpoints. The product itself is the
same binary64 multiplication.

`ray_interval._sum49` then propagates both endpoints through the pinned NumPy
2.3.5 contiguous49-word pattern: eight initial lanes, lane additions at offsets
8/16/24/32/40, the fixed pair tree, bias word48 and the outer +0. Every addition
is monotone. Consequently the numerical score lies inside the two computed
endpoints even though correlations between coordinates and states were dropped.
Signed-zero word identity is not claimed for an interval; numerical order and
argmax ties treat the two zeros equally. The fixed terminal score words are
copied without replacing them by exact payoffs or a new sigmoid expression.

An action a is ruled out only if a legal rival b has L_b>=U_a and b<a, or has
L_b>U_a and b>a. The strict/weak distinction implements the original lowest-ID
tie rule. Illegal rivals never eliminate an action. The surviving action set
may be loose, but contains every actual winner under the stated arithmetic
contract.

This proof is conditional on the actual source/binary/profile executing the
declared reduction pattern, finite intermediates, RN and gradual underflow.
Version strings, a source hash, or finite fixture comparisons alone do not
attest those premises for a different runtime. An actual adapter must close
the numerical-source contract, retain original strict-score comparisons and
refuse any mismatch. It must not claim that successful individual point checks
retroactively prove an unqualified interval bound for all unqueried heads.
A nonfinite interval intermediate is unresolved, not an empty interval.

## An upper bound on the actual ordered value objective

Let C_I(s) be the possible-winner set of a parameter interval. Starting at the
last states, compute

    U_I(s) = max_(a in C_I(s)) F_a(U_I),

using the same stored edge order and the same binary64 operations as above.
Backward induction and monotonicity give v_pi(s)<=U_I(s) for every policy whose
selected actions lie in C_I. This is an upper bound on the original ordered
numeric values themselves; an exact-real Bellman bound is not substituted.

The maximizing tabular actions at different states need not be jointly
representable by one shared head or even one t. That relaxation makes the bound
conservative. Averaging the resulting initial F64 words as exact Fractions
gives an upper bound on J for the whole interval, preserving shared t by the
cover although relaxing statewise choices inside its bound.

The manufactured exhaustive control compares this recurrence with every legal
deterministic policy on a small source-evaluated graph. It includes a stored row
mass different from1 and a zero edge. This is a finite control, not a theorem
that the tabular bound is tight for a shared head.

## Complete cover, pruning and interruption

The search begins with four inclusive integer-key intervals covering all allowed
binary64 t words. Each split partitions [lo,hi] into [lo,mid] and[mid+1,hi].
The midpoint is currently the integer-key midpoint; no real-logit event is used.
Each region retains a proven bound or an explicit uncomputed/unbounded marker.

The best conditional value starts at KEEP. A sampled point computes its complete
actual49-tree argmax, the full ordered policy recurrence and the original exact
checker/PDI for every graph. Negative advantages and harmed worlds stay in the
record. A point may increase the best J only after those computations return.
A region can be removed if its upper is no greater than that best value. A
singleton can instead be removed after its sole point is evaluated. All other
regions remain pending. The maximum pending bound together with the incumbent
is the remaining full-family bound; an uncomputed bound keeps the upper unknown.

Controlled budget exceptions occur before replacing the complete covering state.
Partial work counters survive. A search object allows one `advance` invocation;
it does not grant an automatic retry or a new scientific budget. The state is
not a filesystem transaction and does not claim asynchronous crash recovery.
The original owned writer/owner must supply that separate property later.

The default manufactured cap is64 expansions/64 point attempts. These are not
frozen actual-science budgets. One control deliberately leaves lower .8 and
upper1 after the cap: the tabular relaxation can combine two equal-H states'
incompatible actions. It reports the unresolved gap, not optimality. The method
does not increase its cap until this control happens to finish.

If the frontier is empty, the prototype reports a conditional optimum of the
four-ray numerical recurrence family. It is not an authenticated scientific
optimum or a global147 optimum. In particular, a future actual runner must
replace/qualify point evidence through full stored model reload, original
`strict_scores` and complete original `evaluate` returns before using it as an
authenticated lower bound or pruning another actual region.

## Costs and remaining execution work

All interpolation, interval products/additions, action comparisons, baseline
exact/ordered recurrences, bound DPs, point recurrences and exact certificates
are computation. The component counts attempted/completed stages and scalar
word operations; these are not a complete CPU or peak-memory measurement.
Each point certificate currently invokes the unmodified exact checker and
therefore adds two exact policy DPs and one exact occupancy pass. No such
work is described as free inference or reused merely because H is cached.

The first original-data adapter must authenticate the complete calibration
owner/archive and original170 sources, all four serialized endpoint models per
parent, their B/non-head/radius gates, original H order, cached baseline full
scores and complete value words. It must separately bind the numerical runtime,
source tree, all actual point calls, synchronous raw failure prefixes, final
original quality gate and the original fixed single-child owner. Numerical
points that fail that full path must not enter an authenticated lower bound.

The actual workload and physical retention/CPU caps remain to be frozen after
independent review. Integer-key bisection can spend work on tiny t intervals;
statewise score boxes can remain too loose near coupled switches. No speed or
completion guarantee follows from the manufactured timing. Budget exhaustion,
source mismatch, overflow or retention failure must retain the complete prior
frontier/cost evidence and stop, rather than change a direction, enlarge a cap,
silently replace the arithmetic or reclassify GEN search as fresh confirmation.
