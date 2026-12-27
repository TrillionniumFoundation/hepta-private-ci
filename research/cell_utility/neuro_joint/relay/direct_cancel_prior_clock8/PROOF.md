# A causal forecast with an agreed exchange schedule

## Two hypothetical populations

Condition on all appointment periods, owners and the purchase
mask. No outcome affects those public covariates. The first
two periods have binary outcomes. The later period gets a
constant prediction and is excluded from the optimization.
This assumes the fixture's observed support. Any additional
category on replay stops the comparison.

Let a=8 be the prior strength. Let p contain the two prior
probabilities and put V=1−||p||². In the common model the
Bernoulli rate for the entire panel and period is a single
Beta draw with parameters a p. In the separate model each
owner draws its own such rate. Given these rates the labels
are independent. Different periods use separate draws.

A receiver has t local purchases, and m_j remote observations
from owner j. Let m=sum m_j, u=sum m_j² and n=t+m. Only
completed cumulative snapshots from earlier rounds enter m_j.
For a one-hot outcome Y, E[Y]=p and tr Var(Y)=V. For two
different labels sharing a rate the cross-covariance trace
is V/(a+1) by the variance of a Beta draw. Labels with
independent rates have zero cross-covariance.

The count rule at n visible samples with sum S is

    p_n = (a p + S)/(a+n).

It is the posterior mean in the common model. In the separate
model the posterior mean uses only the t local observations.
The forecasts are computed from counts, without observing
the latent rates.

## Benefits under a common rate

The expected gain of the posterior mean over p in unhalved
Brier units is the expected squared norm of p_n−p. Expanding
the covariance of the sum gives

    tr Var(S) = n V + n(n−1) V/(a+1),
    E ||p_n−p||² = V n / ((a+1)(a+n)).

Subtract the local gain at t to get the common-model gross
advantage over the receiver's local posterior

    G = V a m / ((a+1)(a+t)(a+n)).

This is strictly positive when m>0 for these priors.

## A loss under independent owner rates

Write T for the centered local sum and R for the centered
remote sum. Then p_n−p_t = (R−mT/(a+t))/(a+n).
The two sums are independent with zero means and

    tr Var(T) = V t(a+t)/(a+1),
    tr Var(R) = V (a m+u)/(a+1).

Because the conditional mean of the target given both sums
is the local posterior, the expected excess loss from pooling
is E ||p_n−p_t||². Substitution gives

    H = V [a m+u+t m²/(a+t)] / ((a+1)(a+n)²).

Even with zero transmission cost, pooling independent owner
rates strictly hurts when m>0. At fixed m the distribution
across origins matters through u.

For an exogenous mixture with common-model probability w,
a given fixed schedule has expected improvement

    w sum G − (1−w) sum H − fee.

When the sum of G+H is positive, the break-even probability
is (sum H+fee)/sum(G+H). Strict gain requires w above it.
A threshold at least one cannot be exceeded. If all terms
vanish, the gain is minus the fee. These expectations use
continuous probabilities. The replay instead scores Q18
largest-remainder displays and separately compares realized
losses. Schedules do not estimate w from observed outcomes.

## Exact optimization over fixed plans

Number complete eight-round boundaries from one through B.
Positions between boundaries belong to buckets 0 through B,
including a possibly empty last bucket. A path from 0 to
B+1 through any increasing subset represents exactly one
schedule. With boundary i last chosen, the remote counts at
every subsequent appointment until the next chosen boundary
are fully specified by i and the publicly known appointment
periods. Own counts always advance independently.

The edge i to j scores all appointments in buckets i through
j−1 using i's snapshot and the targeted evaluation mask.
Charge the next exchange only for j≤B. Additive path cost
gives a shortest-path recursion. Among equal costs retaining
the fewest exchanges, then the lexicographically earliest
prefix, preserves this order under every common suffix.
The optimal substructure follows because a fresh snapshot
at j erases all dependency on the earlier exchange choices.
This optimizes the fixed sender schedule for the declared
mixture. Adaptive posterior testing and lossy coding are
outside that optimization.

The maximum of a+n is 72. The integer scale is a multiple
of 100000 and of 2 × 64 × 9 × lcm(1,...,72)³. The benefit
and harm formulas have denominators dividing this scale.
Each conversion is verified exactly. The solver doubles the
objective for w in {0,1/2,1} and uses integer comparisons.
The unchanged-prefix rule skips an exchange exactly when
no owner's public purchase count changes. Such an exchange
can deliver no new label. Its removal leaves every prediction
identical, including its display rounding.

## What must be known in advance

The public clock includes identities of the eight participants,
the horizon in rounds, owner positions, a common round counter,
and a fixed agreement on priors and quota. The warm optimizer
additionally requires appointment periods at all participants,
or an already agreed schedule. In the explicit bitmap case a
scheduler alone knows all slots. Seven pre-existing links carry
a bit per possible exchange, padded to bytes. In the cold case
each nonroot first transmits its period list at two bits per
appointment with a two-byte count. An owner is active each
round until its list ends. Each input and each schedule transfer
adds four request bytes, a four-byte echo and four confirmation
bytes. No identifiers beyond those and the agreed context
are included. The costs assume direct reliable setup links.
Without the public horizon an extra length or an independently
verified terminal signal would be needed.

Only the resulting schedule is delivered. Local forecasts
require the owner's observations and previously delivered
counts, never the period list of another owner. At execution
every whole-tree snapshot consumes 644 bytes, even when
there is no subsequent appointment. Full and local plans
need no input lists or bitmap. Other plans pay the explicit
setup charges even if the optimum is the empty list. These
charges are constant across optimized schedules for a given
panel and do not change their ordering. A direct choice of
the preinstalled local alternative can avoid the charge.
The input tapes reveal appointment timing and period metadata.
That disclosure would require authorization in any real
deployment.

All counterfactuals are evaluated on the same immutable
appointment stream. Alternatives with identical communication
and acquisition schedules use one physical simulator replay
of those events. Every contract individually debits its
complete bill. Data sent, forecasts and purchases are
committed before external audit. The arithmetic assumes
no payment for unverified improvements in the paid-only
comparison. All amounts are illustrative service units.
