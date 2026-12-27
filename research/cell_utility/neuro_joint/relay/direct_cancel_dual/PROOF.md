# Five adversarial worlds suffice for one concealed query

Fix the legal answer support from direct_cancel_guard and a pre-status
probability vector P. Among m>=1 distinct status keys, the assignment
of D for departure, N for normal or C for cancellation is arbitrary
but fixed before a single random query. The action label depends on
the multiset of statuses and the known reservation exception. There
is no assumption that statuses themselves are sampled independently.
We seek a committed one-read policy maximizing the minimum conditional
expected reduction in the sum of squared class errors. Compare that
commitment with not buying and retaining P. A constant price subtracts
from the committed gain. No claim concerns pricing that changes after
the query, refusal to respond or an index-dependent assignment.

## An attainable lower bound

Draw an index uniformly and forecast Q_z on receiving status z. A D
signal determines referral. Assigning unit mass to referral is optimal
then. A C cannot give a decline, so projecting a forecast onto the
remaining feasible labels is weakly better. For a world with status counts
v and true answer y, the expected gain is

    loss(P,y) - sum_z (v_z/m) loss(Q_z,y).

Consider worlds by their known answer. With no D and no C, only all
N is possible. With no D and some C the expression is affine in C's
count between one and m. Use both endpoints. If there is a D, replace
extra departures by whichever nondeparture would give the largest
loss on referral. This cannot improve the expression because the
loss given D is zero. One D and all remaining N, or one D and all
remaining C, includes a minimizer. Thus five rows suffice, with
duplicates permitted when m=1. The argument remains valid when the
initial exception merges the first two answer classes. The verifier
also enumerates every nonnegative count triple summing to m and checks
the same lower bound.

## An upper bound for any committed one-read agent

Take any probability distribution over these five rows. Conditional
on a row, independently permute the statuses uniformly over the keys.
Even a query distribution targeting specific positions has the same
joint law of the returned status and true answer under this mixture.
The agent's pre-observation index and private coin are independent of
the row and reveal no further information once the signal is known.
This reasoning assumes no other status-correlated observations. The
worst fixed assignment cannot be better for the agent than its expected
performance on this adversarial distribution.

Let w_zy be the resulting joint mass, W_z=sum_y w_zy. The Bayes
forecast conditional on z is w_z/W_z for positive mass. Its unconditional
contribution to loss is W_z - sum_y w_zy²/W_z. A zero-mass signal
contributes zero and needs no division. Subtract the sum from the mean
prior loss to get an upper bound. Independently form the Bayes forecasts
and verify their mixture gain. All probability vectors, lower bounds,
upper bounds and price decisions are checked as exact rationals.

The lower bound maximized over the compact convex product of forecast
simplices equals the upper bound minimized over mixture weights. The
payoff is continuous, concave in forecasts and linear in those weights,
so the finite-dimensional minimax theorem applies. The conditional
Bayes forecasts respect the feasible face restrictions automatically.
The permutation argument extends the resulting upper bound beyond
uniform sampling. The constructive lower bound still requires sampling
independently of the assignment. In particular a deterministic visible
selected index need not attain it. No claim about random stopping with
a changed forecast on a skipped action is needed.

## Proposals and verification

For one leg the optimal forecast is exact and the adversary can
concentrate on a label of smallest initial loss. In a two-label case
use the earlier shift with a finer grid. For the nondeparture signal
let r be the shifted referral forecast and a=(1-1/m)(1-r).
A weight a/(a+r) on all N and the remainder on one D and otherwise
N makes the Bayes referral probability after N equal to r when the
signal has positive mass. This gives a close upper bound even on the
discrete grid. At zero-mass boundaries use the same exact verifier.

For three labels SLSQP proposes an N forecast, a C forecast on its
face, and a lower scalar satisfying five gain inequalities. Check
rounded nonnegative probability vectors, and try the first five
inequality multipliers as a normalized mixture. Neither numerical
convergence nor multipliers are trusted. Round proposals to rational
simplex points with denominator 2^40 and keep the previous exact
shift policy whenever it has the better or identical lower bound.
A nonzero optimizer status can have a small verified gap. The code
reports both. Count widths above 10^-7 and decisions undecided at
the registered prices, including an interval whose lower endpoint
equals the price and upper endpoint is higher. Use the lower bound
alone to buy. The option to skip makes the ex ante lower and upper
bounds the corresponding positive parts after fees.

Replay reconstructs and verifies the witness per request even when a
prior-only memo reuses an optimizer result. Ordered commitments include
the exact weights and forecasts and the recorded calls. Available
independent local replays reconstruct all implicit witnesses without
publishing individual journeys, customer fields or a row-to-key map.
A numerical library or platform change may produce another valid
witness but cannot reproduce the frozen byte commitment unless every
bound, weight and decision agrees. The timer includes prior composition,
solver or cache retrieval, and exact checks. It excludes tool reads,
startup, bookkeeping, scoring and network effects.
