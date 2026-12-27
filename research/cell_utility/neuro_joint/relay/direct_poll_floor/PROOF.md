# A primal distribution and a dual receiver

The shared-delay component is a fraction q of the identity assignment
of uniform delay states. Other mass may use any uniform-marginal
coupling. By the matching decomposition in direct_poll_joint the latter
is a mixture of permutations. Group permutations with the same vector
of source bytes at the five destination delay states. Let class zero
be the identity vector. Each class contains the same number of
permutations, the product of factorials of the symbol frequencies.
Independence thus gives the same receiver law as uniform classes.

The effective law is any probability vector p on classes with p0>=q.
Necessity follows by grouping. Conversely use the identity to supply
the required q and one representative permutation for each remaining
class. This description concerns the ninth-slot channel only. It
need not preserve a second message or another timing signal.

## Tight feasibility test

Let A(i,j) be the expected net of deterministic receiver i on class j,
after subtracting the optimal no-message local baseline and the fee.
Its row average m(i) is strictly negative by independence and the
positive fee. The fixed action budget, terminal charges and available
information are the same in both observation trees. Each deterministic
policy uses only the observations that have already arrived. A union
tree includes even zero-weight paths so actions on them are specified.

Find the largest p0 over all probability vectors satisfying
p dot A(i) <= 0 for every i. Denote its optimum by t. A feasible
distribution attaining t rules out strictly profitable purchases for
each q<=t, even allowing private randomization. To solve with an
initial feasible basis, represent p as x plus the remaining mass
1-sum(x) assigned uniformly, with x>=0 and sum(x)<=1. This covers the
simplex. With n classes the objective minus 1/n is
sum_j x_j (1[j=0]-1/n). The policy inequalities become

    sum_j x_j (A(i,j)-m(i)) <= -m(i).

Start with only the budget inequality. Add a maximizing policy at the
current distribution if its expected net is positive. The scalar
stopping dynamic program obtains that policy on the whole observation
tree. Its deployed bytes are replayed to obtain its value in every
class. Each cut removes the current distribution. There are finitely
many policies. At termination, feasibility for the true best response
and optimality for the relaxation give the same bound. The code checks
both sides of every rational simplex solve, using Bland pivots.

Let u>=0 be the dual multiplier for the sum constraint and w_i>=0
those for the generated policies. Then

    u + sum_i w_i (A(i,j)-m(i)) >= 1[j=0]-1/n,
    t = 1/n + u - sum_i w_i m(i).

Rearranging gives sum_i w_i A(i,j) >= 1[j=0]-t for every class.
When t<1 the total W of these multipliers is positive. Draw a single
policy with probability w_i/W before seeing the law. Its guaranteed
expected net is at least (q-t)/W. Thus strict profitability is possible
exactly for q>t. If t=1 even the completely shared case fails. The
guarantee is relative to the best local stopping rule on these fixed
outcomes. We separately compute every precommitted fixed retirement
ordinal and retain its best value, which is no larger than the local
optimum. That difference should not be sold as message value.

For instance the two payoff rows (10,-10,-30) and (10,-30,-10)
need q>3/4 individually. A fair mixture needs only q>2/3. The law
(2/3,1/6,1/6) makes both tie zero. The test includes a constant
negative fallback.

## Deployment accounting

A table contains reachable nodes before retirement. The first byte
packs the kind and peer, action, and fan-out. A second records the
release ordinal. Each observed byte string has a one-byte length and
a two-byte absolute child offset. Unknown events retire. A missing
reply or unknown observation invalidates the next cursor, which causes
retirement before another paid operation. Already paid charges remain.
The local caller supplies the legal current operation and reports,
as well as the external budget guard. This decoder assumes a trusted
prebuilt table. It has no network timeout, transport or recovery logic.

A two-byte header gives policy count and integer weight width. Each
policy carries its weight, two-byte length and table. Coprime integer
weights allow one uniform local ticket draw. Check both ends of every
ticket interval. For each retained policy the replay checks every
reachable path for every distinct signal class and receiver world.
For compared gains M>0 and extra table bytes L, the least positive
repetition count with strictly positive expected total is

    max(1, floor(PRICE * L / M) + 1).

We give this cost once with the existing local policy already
installed, and once if both alternatives must send their policy.
Per-session connection charges stay separate. A fixed ordinal can use
a pre-agreed one-byte limit. Expected amortization is conditional on
reusing the same table and joint-law guarantee, with no right to spend
future gains today. All tables are derived retrospectively here. The
caller and schema are preinstalled. Only summaries and digests leave
the in-memory replay.
