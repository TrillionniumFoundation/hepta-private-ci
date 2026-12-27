# Rebalance conditional forecasts without reneging on the first reply

This optimization covers the same conditional class as the nested
policy. The buyer knows P, the exception flag and m distinct keys.
A commitment buys one uniformly random key and never asks after D.
After a nondeparture z, the buyer who stops receives the fixed external
forecast B_z from direct_cancel_dual. A second key is sampled uniformly
among the remaining keys with independent randomness. Prices are fixed
per status and replies are reliable. The full assignment is arbitrary
and fixed before the draws. Forecasts and continuation rates use only
the status prefix, without further features of a selected position.

## Why every eligible branch can continue

A proposed second purchase after z has net expected benefit h_zu(T)
relative to B_z in each possible remaining count vector u. Authorize
only if every h_zu is strictly positive. Randomization over terminal
forecasts cannot improve squared loss because replacing a forecast
mixture with its mean weakly improves each such payoff. In any world,
raising the continuation probability from x to one adds

    Pr(first reply z) (1-x) h_zu(T)

to the committed gain, a nonnegative amount. If the branch is unused
but some strictly feasible continuation exists, adding it has the
same property. Thus use every eligible branch, with no continuation
coin needed. This conclusion would fail for an arbitrary stop forecast,
a shared budget across tasks or a simultaneous stock constraint.

For each first reply, direct_cancel_dual bounds the value of a single
remaining observation against B_z. A lower above price proves eligibility
and supplies a strictly feasible witness. An upper at or below price
proves ineligibility. Otherwise the computed program may be missing
a branch and the unrestricted adaptive upper is retained. A one-key
task has no second branch. With two keys a second observation reveals
the label perfectly whenever issued.

## Primal system

With eligibility fixed let T_j be the output vector after j in
NN, NC, CN, CC. A departure in either position reveals referral.
Enumerate all count triples v for m keys. The committed gain has form

    f_v(T) = b_v - sum_j A_vj L(T_j,y_v).

Here b_v is prior loss less the first price, the second price weighted
by the first-reply probability on qualifying branches, and the fixed
loss on all nonqualifying branches weighted likewise. The coefficient
A_vj is the ordered sampling probability of j on a qualifying branch,
zero otherwise. For every eligible z and remaining count triple u,
the conditional gain h_zu has exactly the same form with constant
L(B_z,y_zu)-p and remaining-key observation frequencies. Constraints
are h_zu>0. In addition to these rows the verifier independently
recomputes ordered gains for every full world and conditional
payoffs using the one-step evaluator.

A strictly feasible nested policy T0 is available for all retained
branches. The closed problem h_zu>=0 is compact. Every closed-feasible
solution can be mixed with arbitrarily little T0 to obtain strict
feasibility by concavity of all h_zu. By continuity its objective can
be approached arbitrarily closely. Consequently the optimal closed
value equals the strict supremum, even if the latter is unattained.
Use only the strictly verified lower to decide whether to pay the
first fee, with zero additional value for skipping.

## Rational upper and recovery

Take any probability mixture lambda over the full worlds and any
nonnegative multipliers mu for the conditional inequalities. For
every feasible strategy the minimum full gain is at most

    max_T sum_v lambda_v f_v(T) + sum_zu mu_zu h_zu(T).

Use coefficient weights times these multipliers to form a joint
label vector J_j for each terminal signal. Its optimal contribution
to total weighted loss is sum J_j - ||J_j||²/sum J_j, with value
zero at zero mass. Subtract these risks from the combined weighted
constants. Also evaluate the corresponding posterior forecasts using
the original rows and verify exact equality. Nonzero duality gaps
are reported. Neither numerical termination nor a theorem asserting
the existence of multipliers is required to trust a particular bound.

SLSQP supplies tentative forecasts and multipliers. Convert to the
rational grid, normalize only the full-world probabilities and retain
nonnegative conditional multipliers. For every conditional row where
proposal T fails strictness choose a mixture weight e strictly above

    -h(T)/(h(T0)-h(T))

up to and including one. Taking the largest requirement then mixing
(1-e)T + e T0 makes all rows strictly positive. Keep T0 if it gives a
higher or equal minimum gain. For an upper also try the point mass
on the worst full row, and the independent unconstrained upper.
The code retains the tightest verified applicable bound. Evaluating
the same fixture many times provides no new independent population.
