# Deterministic worst-case improvement against the pre-status forecast

Fix a valid reservation. There are m positive, distinct flight/date
keys, each allowing a status in D,N,C. Let S be the initial set of
feasible answers. It includes referral and request for confirmation,
and also decline unless a reservation exception is already active.
The no-purchase forecast P is a probability vector supported on S.
No positivity is needed within S. In contrast, the status support in
this minimax calculation is the legal Cartesian product even when a
fitted model places zero mass on a particular assignment. One pays
p>=0 per distinct status request. The mandatory booking call is common.

## What a terminal transcript certifies

Suppose the feasible answer set at the transcript is a nonempty T.
Let u be the total mass of P outside T. Set Q to zero outside T and
to P_i+u/|T| on T. It is a probability vector and the Euclidean
projection onto that simplex face. For every y in T, Q-e_y sums to
zero on T, while P-Q is constant there. Hence the realized gross
gain is exactly

    ||P-e_y||² - ||Q-e_y||² = ||P-Q||²
                            = sum_{i outside T} P_i² + u²/|T|.

For any other forecast R, average its improvement under a distribution
over answers equal to Q. The mean improvement is the above expression
minus ||R-Q||² by the squared-loss identity. Every answer of positive
mass is feasible at this transcript. The minimum over T cannot be
larger than that mean. This proves optimality and uniqueness of Q for
worst-case gross gain, even at zero masses. After k calls subtract
k p. Projecting after a purchase protects gross gain only. A prefix
of normal statuses leaving T=S forces Q=P and a strictly negative
net result for positive fees.

## Ex ante value and equality

Let L be the smallest initial loss ||P-e_y||² over y in S and h the
hard cap on status reads. Under a deterministic policy evaluated in
the worst case over all supported assignments, the sharp value is

    0                        when h < m,
    max(0, L - m p)          otherwise.

For an upper bound follow the specific branch returning N to every
query until at most one key is left. At any strict prefix with all
observations N, every answer in S remains feasible. A D on a remaining
key yields referral. All remaining N yield the nondeparture default.
With no exception a remaining C yields confirmation. With an existing
exception the default already requires confirmation and decline is
absent from S. If the policy stops at such a prefix after k calls, its
worst gain there is at most -k p by the preceding result.

If it reaches the last key, choose its status to realize any minimizing
label for L, using the same alternatives. The gain cannot exceed
L-m p since even the best final forecast has nonnegative loss. The
adversarial branch fixes a single compatible assignment for any given
deterministic policy. Other prefixes need not preserve S. In particular,
a C removes decline when still possible and a D resolves the task
immediately. The upper bound never requires all branches to remain
ambiguous. Repeated queries acquire no new information from this
unchanged fixture.

The no-query choice attains zero. When h>=m, read in any fixed order,
stop on the first D or after all keys, and put unit mass on the answer.
For realized label y and k<=m calls the net gain equals

    (L-m p) + (||P-e_y||²-L) + (m-k)p.

This plan attains its own minimum L-m p. Equality requires a minimizing
label and either k=m or p=0. All-N up to the last leg can realize
every minimizing label with k=m. If p>0 an earlier D releases exactly
(m-k)p relative to reading all m keys. A nonpositive L-m p leads to
skipping, with ties conservatively resolved by no purchase. The proof
allows other optimal policies. It does not establish uniqueness of the
order. Neither a budget in expectation nor an expectation over a hidden
private coin with an oblivious assignment is covered.

## Optional shortening

After a strictly positive commitment G=L-mp, stop at the first
prefix for which the projection guarantee minus accrued fees is at
least G. Such a prefix exists no later than exact resolution. This
test can terminate on a cancellation with unknown remaining statuses,
where the forecast still has two possible answers. It does not certify
the label itself. In this policy proper-subset stopping means an
unresolved, purchased prefix. Exact resolution is counted separately.
The guard reserves m status fees before querying. Releases are computed
from the observed number of calls. For one-step and two-step controls
the reserve instead uses the maximum path length of the chosen tree.
All comparisons score actual simulated outcomes after the decision lock.
There is no financial payment or action execution.

Synthetic controls enumerate all three-way status worlds, the
information-compatible answers, each next action and stopping policy
via backward induction for m up to three. Priors on the denominator-six
grid project to points on the denominator-twelve grid for every
nonempty face in three classes. An independent finite maximization
checks these projections, including zeros. The experiment also checks
early termination, skipped purchases, the price tie and a paid projected
counterexample. None of those checks extends this simplified support
or its shadow outcome metric to a live airline.
