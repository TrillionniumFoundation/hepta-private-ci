# Endpoint, first-hit and ever-hit are different output contracts

## Scope and actual architecture

This is a structural diagnosis, not a new policy candidate. The recovered fit53
training-final checkpoint is `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`.
Its original `joint_model.py::forward_row` and the pinned native
`policy.rs::scores` both define one Belief scalar `p=sigmoid(out[3])` and terminal
scores `Q_Put=1-2p`, `Q_Call=2p-1`. Every possible edit to existing network words
preserves that decoder identity in real arithmetic. The current declared target
is **the sign at the fixed deadline**, including an early submission. Its two
labels are complementary, so this output contract is appropriate for that
target. No claim below turns the current endpoint task into a first-passage task
or diagnoses its observed generalization losses by changing the task definition.

The physical benchmark is a finite 33-state CTMC: 31 active coordinates, lower
refractory state 31 and upper refractory state 32. A boundary event is the
active-to-refractory jump, not merely being on one side of zero and not the
sensor REPAIR action. Refractory recovery returns to an active coordinate. The
old two public schedules have six piecewise-constant drive intervals; time is
the sum of their durations, not the integer tick alone.

## 1. Exact event algebra

Start in an active state with no previous boundary event. For a finite horizon
T, write U={at least one upper boundary event by T}, L={at least one lower event
by T}. Their joint cells are p00=P(neither), p10=P(U only), p01=P(L only),
p11=P(both). They are disjoint and sum to one. Therefore

    qU = p10+p11,  qL = p01+p11,
    qU+qL-1 = p11-p00.

A decoder constrained to `(p,1-p)` can represent these two marginals at a fixed
input **if and only if** p11=p00. Both events being possible, and neither being
possible, do not alone prove inequality at every particular input: accidental
equality is possible. The full joint law has three degrees of freedom and is
not determined by the two marginals. The claim concerns this fixed decoder,
not an assertion that an arbitrary real number could never encode information.

For any p, the maximum absolute error of `(p,1-p)` against `(qU,qL)` is at least
`abs(qU+qL-1)/2`, by the triangle inequality. This lower bound is attainable at
`p=(qU+1-qL)/2`, which is in [0,1]. Thus it is the exact minimax probability
error. If separate terminal payoffs were +1 for the corresponding hit and -1
otherwise, the analogous maximum score error is at least `abs(qU+qL-1)`.
That latter statement assumes these new payoffs explicitly; it is not a value
loss bound for the existing endpoint-policy objective.

For any bounded-rate process with an active initial law, qU,qL tend to zero as
T tends to zero. Hence this complementary decoder cannot represent the whole
ever-hit horizon family. For a fixed irreducible finite reset CTMC, both events
eventually occur almost surely, so qU,qL tend to one as T tends to infinity.
For finite T>0 and positive admissible rates, a no-jump path gives p00>0; a
finite path hitting, recovering and hitting the other boundary gives p11>0.
These support statements do not replace the fixed-point sum test above.

## 2. Three first-passage contracts

Let tau be the first boundary-event time and J its channel. The three events
`tau>T`, `tau<=T,J=upper`, `tau<=T,J=lower` form a partition. The two unconditioned
first-hit channel probabilities sum to `1-P(tau>T)`, not generally one.
Conditioning on `tau<=T` makes the winner channels complementary when that
conditioning event has positive probability; the event probability must still
be retained if the payoff or decision uses whether a hit occurred.

To compute first-hit probabilities, make both refractory rows absorbing and
propagate the piecewise schedule. Before the first hit no reset has occurred,
so the result uses only the active generator block and its boundary exits.
This is independent of recovery and reset rows from an active virgin start.
It does not make endpoint or repeated-hit probabilities reset-independent.

Endpoint sign `1{coordinate(X_T)>0}` is a third, different binary event. It can
change without a boundary hit, and a reset can change the relation between a
previous boundary event and the endpoint sign. Its complement is sign<=0,
including the zero coordinate, exactly as the current benchmark specifies.

## 3. Markov state needed for ever-hit semantics

Augment physical state X by two persistent flags `(F_U,F_L)`. On an original
jump i->j of rate G_ij, the augmented destination is

    (j, F_U OR 1{i active,j upper_ref}, F_L OR 1{i active,j lower_ref}).

The diagonal remains minus the total original exit rate. Recovery never clears
flags. This defines a conservative CTMC on the simple 33*4=132-state carrier;
some flag/refractory combinations are unreachable from the virgin active start.
The four terminal flag masses give the joint event law exactly. First-winner
semantics instead need a none/upper/lower memory or absorbing boundary states.

When hits are latent, the sufficient filter is a belief over the augmented
state, not an observed pair of Boolean flags. An observation emission depending
on X is applied to every matching flag copy and the joint mass is renormalized.
A physical-state-only marginal generally loses the flag history needed for
future ever-hit updates. Two independent marginal outputs suffice to expose
two marginal forecasts at one horizon, but do not by themselves reconstruct
the joint law or establish correct filtering. A four-cell probability output
or an explicitly proved sufficient representation preserves joint consistency.

Typed output contracts should distinguish `EndpointSign`,
`FirstHitWinnerWithNoHit`, `FirstHitWinnerConditionalOnHit`, and `EverHitJoint`.
An existing fixed complementary decoder cannot be changed into the last two
unconditioned event contracts solely by modifying its existing network values.
It needs a versioned output/state extension or a different declared task.
This is a structural scope test for weight programming, not a production
admission rule or evidence that an architectural extension improves P&L.

## 4. Killed-generator identities and executable finite evidence

For an event set E, remove the forbidden off-diagonal event rates, retaining
the original diagonal. The resulting substochastic killed semigroup retains
exactly the paths with no E event. With an active initial mass and ordered
products over schedule intervals,

    S_noU = initial * product(exp(dt K_noU)) * 1,
    S_noL = initial * product(exp(dt K_noL)) * 1,
    S_none = initial * product(exp(dt K_noUorL)) * 1,
    P(both) = 1 - S_noU - S_noL + S_none.

These identities are checked against the 132-state flag propagation. First-hit
channel masses and endpoint sign are computed separately. Both original public
schedules and both frozen learned/reference physical generators are reported;
no favorable subset or new schedule is selected.

## 5. Exact-real, literal F64 and machine-execution boundaries

Stored F64 generator rows need not sum to zero as exact binary rationals.
Interpret their nonnegative off-diagonal words exactly and set each diagonal
to minus their exact sum. All certified probabilities in this experiment are
for this explicitly **row-conservative dyadic reconstruction**. Reference
off-diagonal words are produced by the pinned original independent constructor
from its frozen raw values; learned words come directly from the actual stored
checkpoint. The constructor's own F64 rounding is part of those declared inputs.
This is a finite benchmark model, not an exact continuum diffusion.

If epsilon_d is the maximum exact absolute literal row sum for drive d, the
literal generator differs from the corrected one only on the diagonal. For
x=sum(dt*epsilon_d)<1, the induced infinity-norm difference between the exact
literal and conservative schedule semigroups is at most
`exp(x)-1 <= x/(1-x)`, by variation of constants and the conservative
semigroup contraction. Killed and flag lifts have the same bound. This bound
does not certify the floating-point matrix-exponential implementation or policy
forward; neither is called for a quality test here.

For the conservative model, choose a power-of-two uniformization rate R at
least every exit rate. Every embedded kernel is nonnegative and sub-stochastic.
The row-vector semigroup is a Poisson mixture of powers. Fixed-point integers
with 512 fractional bits round every product/division outward. `exp(-x)` is
bounded through a positive Taylor series for `exp(z)`, z<=1/2, reciprocal and
outward squaring. A geometric bound on the remaining Poisson tail is added to
every component; the true input mass is at most one. Six ordered intervals
propagate without midpoint substitution. The output intervals, not a tolerance
check against a floating-point library, support any claimed strict probability
inequality. A separate SciPy computation is only a numerical cross-check.
