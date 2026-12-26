# Exact value of purchased outcomes under a shared prefix

## What is fixed

Use the earlier [joint margin](../direct_flight_jointfloor/PROOF.md)
on the two profiles with five or six candidates. Preserve the shorter
and empty cases for evaluation only. The controller never knows the
profile at runtime. The first open opportunity is bought with
probability 1/3. The second is always bought, including after a paid
failure. Only the first constraint is forced by optimality on the
one-candidate profile. At two candidates the persistent-law expected
attempt count is at most (3/4)/3+1/4=1/2, hence expected regret at least
2 there. The fixed comparator b=49/16 gives the upper bound 17/16.
This does not prove tightness under a switch. Earlier paid failures
are impossible under persistence, so they also do not force the
second action in those histories. The two compared classes have the
same explicit restriction.

## Why purchase marginals suffice without feedback

There are at most six offers. The gate process is independent of the
law and the purchase choices. A reply-blind policy can pre-sample a
binary schedule for six openings. Its realized purchase at j, if j
exists, may depend on its own earlier choices. Monetary objectives
depend only on the marginal at j. The vector of free marginals at
openings 3 to 6 lies in the four-dimensional unit cube, and every
such vector is achievable by mixing its 16 vertices. This is a
finite exact reduction, including policies with private randomness
and retained purchase histories.

A fair synthetic response after a purchase is independent of all
physical replies and gate coins. Propagate its prefix probabilities
on the ternary tree of decline, paid failure and paid success to get
marginals q_j conditional on reaching j open offers. For zero-based
candidate slot i, the chance it is bought is

    A_i = sum from j=0 to i of C(i,j) q_(j+1) / 2^(i+1).

This follows by counting earlier open gates and requiring the
present one. The expected gain under a projected law bit z_i is
A_i times ((1+z_i)Y/(2k)−11). Reproject by uniform positions to get
the full payment vector. Independently, choose a single uniform
threshold and buy at j exactly when q_j exceeds it. The resulting
finite mixture of schedules has the same marginals. Both methods
must agree on every law's net and attempts. Paid observations never
affect the physical reply itself.

This equality is about expected additive amounts. It does not make
the joint trajectory distributions identical. In particular, if
the true total expected attempt count depends on the law, no
reply-blind controller here can reproduce the count on every law,
because gate and schedule probabilities are law-independent. Hiding
real replies preserves even the expected attempt count and net on
the all-independent law. Elsewhere the amount spent can change.

## Adaptive separation

For each profile and law use the nonnegative shifted cost

    16 − min(C,b−O_l) − G_l.

Here C is mandatory income, b the best fixed worst regret, O_l the
incremental oracle income and G_l the policy's incremental income.
The offset 16 exceeds b in these cases, so all costs are nonnegative.
This equals 16 minus that law's joint margin. A controller may draw
a pair of deterministic trees, then choose the first (decline root)
with probability 2/3 or the second (purchase root) with probability
1/3. This class can realize any randomized history policy with the
specified first and second purchase behavior. Pre-sample all internal
random choices conditional on the first decision separately, then
couple the two conditional tapes independently into a distribution
on pairs.

For a dual mixture over profile-law pairs, minimizing cost is
equivalent to minimizing expected regret because the remaining
offsets are policy-independent. Take each profile's [unconditional
history masses](../direct_flight_uniform/PROOF.md), weighted by
its own projected dual prices and divided by its common integer
scale. Sum prices only at identical visible histories. A history
outside a shorter profile's horizon contributes zero there. Work
entirely with integers after clearing rational denominators.
Backward substitution always buys at the three second-offer nodes
and elsewhere takes the cheaper continuation. The first decision
is fixed at each root, so their descendants optimize independently.
Per-profile prices are combined before choosing, avoiding target
information at runtime.

The exact restricted game over generated pairs uses the earlier
integer simplex. Its feasible row mixture gives a lower bound on
achievable joint margin. The best response to the restricted law
mixture gives an upper bound. Equality proves the exact game value.
Keep any gap after 256 offers. At three candidates, the two roots
have two and four reachable third-offer nodes respectively. All
64 deterministic continuation pairs are tested against the oracle.

## Necessary and sufficient equivalence criterion

Let B be the reply-blind set, A the adaptive set. Then B lies in A.
Their finite minimax values are equal exactly when *some* optimal
nature mixture for B already caps every adaptive best response at
the blind value. Sufficiency follows by sandwiching the feasible
blind value between bounds. For necessity, choose an optimal
nature mixture of A. Every B response is feasible for A, and a
B optimizer attains at least the supposed common value against
this mixture. Thus the mixture is optimal for B too. A gap against
one selected blind dual alone cannot prove strict improvement.
A feasible adaptive lower strictly above the blind upper can.

## Pricing

Aggregate equal positive-weight trees across the pair distribution
and give the sender the resulting probability vector. Install and
replay the [exact bank](../direct_flight_fsm/PROOF.md) before
computing all amounts. A cold bank includes a one-byte echo and
costs an additional 16 if two dedicated writes are needed. For a
preagreed public menu report the number of distinct legal choices
required. This is an assumption, not another timing measurement.
Also report the byte excess for a shared spending-bit field, a
changing scheduler, or a separately transmitted ordinal and echo.
The movement tariff presumes additional receivers have the bank.
Some comparisons count selector bytes on both sides and therefore
cancel. For a difference g in worst joint margin, extra bank cost
D and b batches, require bg>D for strict improvement on this
criterion. This does not imply additional net profit versus a
policy that never pays for follow-up. CPU and software provisioning
are outside these byte counts.
