# One controller for all mixtures of the twenty training laws

All four diagnostic panel results of the two-pair search are known.
The nine-person study is closed to this experiment. Use the same 24 GRID
networks, fixed on/off books, 328-dimensional two-pair allocation, Q24
settlement, empirical cutoffs, observations, costs and passive maturity.
Do not change content, do not select networks, and do not train on the
other panels. Participants are groups for *training and valuation only*.
A deployed action cannot read identity. Compare to all-on on the same law.

## Target

At each network, allow an arbitrary convex mixture of the twenty empirical
training distributions over records. A participant need not be redrawn at
every node and the conditional weights must update by Bayes' rule. Derive
a lower bound for the **difference**, in the same mixture, of root utilities
of two deterministic feedback policies. Price both the fixed and the
recursive utilities. The recursion is nonlinear. Gains on each individual
alone need not persist on a mixture. Prove the bound before revaluation,
and check it on random mixtures using an independent weighted recursion.

## Method

Start at all-on. Optimize the worst lower first-order increase over the
training laws using a finite linear program. Include exact trading
constraints, under both utility criteria. Use a deterministic table of
nonpositive deviations from all-on. Keep these separate searches.

* Protect utility for every mixture under both price systems.
* Also require nonincrease of the four mean standardized losses on every
  mixture. Use the reduction in losses as four further objectives in the
  same minimum, divided by eight as in the linear part of terminal utility.
* As an intermediate control, impose these four loss constraints on the
  equal-person training mixture only. Keep the same individual utility
  protections. Compare to the two unrestricted optima already frozen.

Report actual directional bounds, feasibility, and any solver failures.
Include a feasible all-on fallback for every criterion. For each direction
evaluate fractions 1, 1/2, ..., 1/1024 with integer settlement. Recompute
the actual lower bound for each integer policy. Choose the largest verified
minimum above 1e-10 in transformed units under the corresponding protection,
ties to larger step. If none qualify, retain all-on. Only claim that this
step improves on the specified training mixtures under the stated checks.
Numerical tolerance is not a formal guarantee. A linear program solves a
directional subproblem, not the global nonlinear portfolio.

## Diagnostics

Freeze all 72 choices, realized words, and sources before computing their
transfer scores. Use the four original and additional recording groups
and no other data. Require complete support and identical payment margins.
Compare moving and fixed CE with all-on, each mean head loss, worst and
best individual CE differences after averaging across networks, number of
people improved or harmed. Report zero policies separately and include
them in all averages. No data-dependent adoption, no claims for individuals
outside the empirical mixture set.
