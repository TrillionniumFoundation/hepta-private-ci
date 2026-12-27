# Two paid status reads under a fixed hidden assignment

Let P be the known pre-read forecast and y the correct label determined
by the known exception and unknown count triple (D,N,C). The m keys
are distinct. An informed status provider cannot change their assignment
upon observing the agent's position. We optimize the expected decrease
in multiclass Brier loss net of fees in the worst fixed assignment,
with expectation over independent private randomness. A commitment
always buys the first observation. The skip alternative leaves P
unchanged. Randomizing this initial buy with probability b only scales
the minimum committed net gain by b, so taking the positive part is
exact under this restriction.

## Constructive lower bound

Uniformly sample without replacement. Stop on D and report the known
label, since another read cannot improve it. For first reply z in
{N,C} and m>=2 let a_z be the probability of continuing. If stopping,
predict Q_z. Otherwise pay the second price and forecast Q_zw after
w in {N,C}, or exactly refer after D. For m=1 report the answer
directly. Write s_z for the count fraction of z and s_zw for the
probability of seeing z then w, namely v_z(v_w-[z=w])/[m(m-1)].
The net gain for a committed policy at price p is

    L(P,y) - p - sum_z [(1-a_z) s_z L(Q_z,y)
                       + a_z (p s_z + sum_w s_zw L(Q_zw,y))].

The p s_z term includes cases of D on the second call. Evaluate the
minimum over all integer triples and reconstruct from ordered prefixes
including D. Counts are sufficient for this strategy without any
assumption of independent labels or random assignments. Mandatory
continuation fixes both a_z=1. One question fixes both at zero.

## Universal upper bound for the same information

Choose a distribution on count triples. For each triple distribute
the statuses over the m positions uniformly. The first position
selected using private randomness has no information about this
assignment. Conditional on a first reply every fresh position has
the same distribution. Internal random draws or index labels cannot
change the joint distribution of label and returned statuses for
a fixed prefix. Thus arbitrary adaptive selection of distinct keys
has the same attainable Bayes optimum against this distribution as
uniform sampling. Repeated keys cannot help at nonnegative prices
when stopping is permitted and are excluded by contract.

Let J_z and J_zw be the joint class-mass vectors after each indicated
prefix, before applying a stopping decision. The optimal weighted
risk on a mass vector J is R(J)=sum J-||J||²/sum J, defined as zero
at zero mass. Use Q=J/sum J for positive mass. At z choose the lower
of R(J_z) and p sum J_z + sum_w R(J_zw). For the mandatory continuation
arm use only the latter. Subtract the resulting costs and the price
of the first call from the mean prior loss. This is an upper bound
for the worst fixed assignment. Independently evaluate the resulting
deterministic Bayes stopping strategy by ordered prefixes. If a branch
has zero probability, its selected forecast is immaterial.

The set of mixtures over the finite stopping patterns and compact
forecast simplices can be represented by the convex hull of their
finite-dimensional payoff vectors. The finite-dimensional minimax
theorem for bilinear payoffs yields matching optimal bounds. Any
mixture can be represented by its two conditional continuation
probabilities and the mean terminal forecast on each visited prefix.
Its conditional mixture weights on history-compatible strategies
are independent of the underlying count triple because uniform
sampling has the same prefix likelihood for those strategies. Convexity
of squared loss ensures the mean forecast weakly improves this mixture.
Thus the lower-bound parameterization is sufficient. The numerical
solver itself need not attain this value. Every accepted proposal is
checked using exact rational arithmetic.

These guarantees average over independent private draws. One realized
trajectory can lose. Furthermore, a policy with high ex ante value
need not recover the marginal fee on every renewed decision after
the first reply. The conditional acceptance test in direct_cancel_gate
requires a distinct forecast and comparison at that later time.

## How proposals are obtained

Start with the previous single-read witness. For compulsory follow-up
use two continuation probabilities fixed at one. For optional follow-up
seed the lower with the stronger of single and compulsory and seed
the upper by evaluating their world mixtures against the larger class.
A direct SLSQP search uses six posterior vectors and the two follow-up
probabilities. Rounded multipliers on count inequalities propose dual
weights. The search coordinates do not make the objective jointly
concave. Unused branches can stall even on tiny examples.

If the exact gap exceeds 10^-7, try a dual SLSQP proposal on the
Bayes-risk envelope, smoothing zero masses for proposals only.
Use the resulting posterior forecasts for another primal proposal.
Finally solve successive finite matrix games when needed, adding
a best response to each world distribution. A mixed response is
compressed to a probability of continuation and conditional forecast
per prefix before rational rounding. If the LP fails or 120 iterations
are exhausted the incumbent interval stands. SLSQP status offsets
are 0 for the original primal, 100 for the dual and 200 for the
warm restart. LP status has offset 300. All improvements, bounds,
fee decisions and the final intervals are evaluated directly on
rational witnesses, independent of numerical termination. Smoothing
and LP solver tolerances play no part in those verified conclusions.
