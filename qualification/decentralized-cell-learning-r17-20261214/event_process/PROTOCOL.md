# R17 conditional retry-event process — frozen validation protocol

Status: mathematical adapter research; no new task/user/model data and no production changes.
Date: 2026-12-14. Freeze this protocol before running check.py.

## Scope and hypotheses

The new item is the sharp conversion from a retry-policy conservative-gain null to a
Bernoulli event cap. Generic predictable betting, mixtures, alpha spending and local
ledgers already exist in Chain V2 and in primary statistical literature; they are
not new contributions here. Read-only source: Trillionnium-Chain commit
012bc4a49e38ecf83785ff8f90bdd0f8e4d86d33, scripts/dev_clustered_usefulness.py.

At step t, freeze or predictably select A/B, target task population, cost bounds and
bet using only the past. Draw two conditionally independent fresh tasks from that
same target population, run A on one and B on the other, and measure correct binary
success. Every Z_t therefore uses two new task executions, not a same-task retry.
Let q_t=P(A fails|past), p_t=P(B succeeds|past), C_t be a trustworthy upper bound on
complete B execution cost, rho_t additional per-retry cost, v_t all per-policy gate
cost; K_t=C_t+rho_t. Costs use success value 1 and are nonnegative.

A separate valid perfect-gate/reset/draft contract connects these marginals to an
operational same-task A-then-B policy. Its conditional expected gain over A is at
least g_t=max(0,q_t+p_t-1)-K_t*q_t-v_t for every feasible execution coupling.
The tested null is g_t<=0 almost surely at EVERY conditional step, not only a
historical static null or an overall time-average null.

For K+v<1, proposed sharp cap is m=(1+v)^2/[4(1-K)] if
1+v<=2(1-K), and m=K+v otherwise. For K+v>=1, m=1.
Conditional independence gives E[Z_t|past]=q_t*p_t<=m_t.
The standard process M_0=1, M_t=M_(t-1)*(1+lambda_t*(Z_t-m_t)) is nonnegative
and a supermartingale for predictable 0<=lambda_t<=1/m_t.
Rejecting the intersection null cannot identify a time/configuration, certify the
final winner, positive average utility, future persistence, payment or adoption.

## Exact validation, fixed before execution

Use only Python standard-library Fraction arithmetic and small exhaustive trees.
No Monte Carlo, old panels, cloud model calls, or repeated large replay.

1. Cost grid K=i/8 for i=0..12, v=j/8 for j=0..8. On q,p in {0,1/24,...,1},
   check null feasibility equivalence and event bound. Compare the closed form
   against the exact finite set of all piecewise-quadratic breakpoints and vertex.
   Construct attaining witnesses and minimal-overlap couplings. Check the branch
   equality and both sides of K+v=1 with exact rational boundary examples.
2. At each parameter pair check factors at lambda fractions 0,1/4,1/2,1 times
   1/m for Z=0,1; check expected factors at event probabilities 0,m/2,m.
3. Enumerate all depth-12 Bernoulli outcome trees for four preregistered processes:
   fixed cap 1/3 with lambda=3; fixed cap with half-max betting; adaptive selected
   caps from (K,v)=(0,0),(1/4,0),(1/2,0),(1/2,1/8), selected only from past;
   and the same adaptive process with some conditional probabilities m/2.
   Use predictable bets specified in source before execution. Verify conditional
   nonnegativity, nonincreasing expected wealth, total probability 1, and first-
   crossing probabilities at alpha=1/20 and 1/4. Numerical trees corroborate the
   symbolic infinite-time proof; finite trees are not that proof.
4. Exact negative controls: (a) same-task pairing violates the independent-event
   cap; (b) replaying one old independent pair violates conditional freshness;
   (c) three positive-gain steps followed by nine negative-gain steps have zero
   total gain yet cross at alpha=1/20 with probability 1; (d) post-outcome bets,
   selected maxima and free restarts invalidate the stated test process.
5. Compare mathematical event score (Z-m)/max(m,1-m), in [-1,1], with V2's
   score domain without calling it a net-gain Measurement. Do not modify or feed
   fabricated loss/cost rows into the existing ledger. Bind the read-only V2
   source hash and frozen prior package hashes in the manifest.

All outcomes, including failed checks, must remain visible. The check output is
create-only; reproduction uses a different output path. The script must reject
Python -O. This package has no sampler, authenticated cost meter, reward command,
remote rollback protection, deployment or acceptance authority.
