# How much can a causal receiver recover?

## The admissible forecast

Each scheduled appointment carries an owner and a period.
The calendar r for that period is fixed. The paid mask
buys the owner's first k appointments in periods one and
two, irrespective of hidden outcomes. Within a round a
local update follows the forecast. Remote counts are the
last completed tree snapshots. Schedules and visibility
are deterministic. The task is to minimize expected
unhalved Brier loss per appointment under these conditions.

Write Y for the new outcome's one-hot vector and F for
the available observations. For any F-measurable report p
the squared loss decomposes conditionally as

    E[||p−Y||² | F] = E[||q_F−Y||² | F] + ||p−q_F||²,
    q_F = E[Y | F].

Thus reporting q_F simultaneously attains the lowest
expected loss on all the designated scoring sets. This
relies on forecasts leaving purchases and later demand
unchanged. Local and synchronized oracles know the same
law and histograms beforehand. Their difference measures
information value given this unusually strong knowledge.
A trained readout without the histograms can benefit from
sharing for other reasons, such as estimating the law.

## Three hypothetical laws

Hold the position of each period, ownership and clock fixed.
Within a stratum of size N let h be its class totals, q=h/N,
V=1−||q||² and D=||q−r||². At a target with t visible
prior samples from that stratum, t<N. For uniform random
permutation the visible positions may be noncontiguous.
Let S be their categorical counts. Then

    q_F = (h−S)/(N−t),
    E[S] = t q,
    tr Var(S) = t(N−t)V/(N−1)  if N>1.

The last identity follows by expanding the variance. Each
pair of distinct positions has covariance trace −V/(N−1)
because the total is constant. Empty strata have no targets.
A singleton's dispersion is zero. The attained expected
gain over the calendar is therefore

    E ||q_F−r||² = D + V t / ((N−1)(N−t)).

D is the gain of the best fixed distribution per stratum,
including the owner where allowed. The second term is the
extra expected gain from using visible observations. This
term can rise near the end of a finite inventory.

* Independent permutations within each owner and period
  imply that other owners are conditionally irrelevant.
  Both oracles use the same local t.
* Independent permutations within whole periods pool owners.
  The local t counts only own acquired observations and
  synchronization adds previous paid remote counts. For
  m additional visible observations the conditional-mean
  advantage in expectation is exactly
  V N m / ((N−1)(N−t)(N−t−m)) when N>1.
* Independent draws at the pooled period frequencies make
  all earlier observations irrelevant. Both oracles get D.

These expressions condition on exogenous schedules. For a
counterexample take two ones and two zeros, reveal two labels
and forecast the third only when the first two coincide.
Against a fair calendar, the gain on this selected subset
is 1/2 for binary unhalved Brier. Plugging t=2 into the
fixed-position formula gives 1/6. Conditioning on selection
changes the exposed count distribution. This is one reason
not to extend the ceiling to adaptive purchases.

## What the decision needs to see

Under pooling, with externally provided h and known exposure
sizes, the receiver needs only S. In the archive the nonempty
support of each period has at most two classes. With binary
totals h0 and h1, local exposure L and remote exposure m,
write a for the local count of class zero and x for the
remote count of class zero. Public h,L,m and private a
imply the exact interval

    max(0, m−h1+L−a) ≤ x ≤ min(m, h0−a).

All integers inside it are possible and give distinct
conditional probabilities (h0−a−x)/(N−L−m).
Let s=N−L−m>0. The number of possible integers is

    1 + min(m, s, h0−a, h1−L+a).

It is bounded by R = 1 + min(m,s,h0,h1). This is attainable
over legal local states. With z=R−1, remove L local items
while leaving at least z of each class. This is possible
because h0,h1≥z and m+s≥2z. Consequently an exact
fixed-width, single-use remote summary requires at least
ceil(log2 R) bits in the worst local state. The sender can
transmit x modulo R without seeing a. The receiver chooses
the unique congruent value in its interval. A single class
requires zero bits. The adjacent conditional probabilities
also differ by at least 1/N. Here N≤5,552, so nearest Q18
binary reports remain distinct.

This is the size of one sufficient statistic from an
aggregator already holding the joint remote count. It
assumes the local and remote exposure sizes and histogram
are shared. The bound does not price aggregation, control
messages, fresh request identifiers or confirmations. It
does not add across a sequence, where earlier messages
can be reused. If the exposure size is unknown, the same
count x may yield different denominators. With unknown
histograms two possible populations can require different
forecasts even before the first purchase. Under independence
across owners, no remote statistic is needed by the oracle.

## Charges, Q18 and strict profitability

For any evaluation subset of size M let G be its oracle
gain over the default, B its best fixed gain, A its total
acquisition count over the deployment and W its total bytes.
At read price c and byte price b the economic margin is

    G − A c − W b.

The two independent side deployments sum all terms without
sharing observations. A census adds 2000 per deployed panel
to A. Paying for all missing statuses on complete evaluation
replaces A by the number of appointments. Expected advantage
over the already informed fixed oracle uses G−B in place
of G. Against the matching local oracle the gross gain is
G_sync−G_local and reads cancel. At W>0 the network improves
the local oracle strictly when b<(G_sync−G_local)/W. For
positive A, strict advantage over the free calendar requires
c<(G−Wb)/A. A nonpositive threshold cannot admit a
nonnegative price. For zero quantity use the undivided
strict inequality. Thresholds for other prices follow from
the same expression. The report computes them as fractions.

The exact formulas attain continuous conditional means.
On binary support rounding the first probability to a
multiple of 1/Q and using the complement costs at most
2(1/(2Q))² per score. Here Q=2^18. The nearest rule permits
either choice on a tie. The total Q18 oracle gain lies
between G−M/(2Q²) and G. For a comparison between two
individually optimized Q18 reports, each can lose at most
that much. The difference thus moves either way by at most
M/(2Q²). When their conditional means coincide exactly,
the two displayed risks coincide too. Thresholds touching
the uncertainty interval remain undecided unless equality
follows directly. This discretization statement concerns
optimal reports under each stated law. It says nothing
about the calibration of the practical learner.
