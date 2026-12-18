# R17 population-marginal continuation protocol

Frozen on 2026-12-14 before the finite verification or sample-threshold tables.
This is a new mathematical continuation, not a change to the frozen circuit or
independent-review packages. Preliminary algebra determines this protocol.
No historical task panel is read and no model calls or new user outcomes occur.

## Question and required assumptions

The previous circuit interval fixes empirical marginals. Here the target is a
population lower utility under all couplings of population marginals:

`L(q,c,F) = 1-q-c + integral_0^q Q_F(s) ds - rho*q - v`.

`q=P(A fails)`, `c=E[C_A]`, and `F` is the CDF of `U_B=Y_B-C_B`.
Assume known `0 <= C_A,C_B <= Cmax`, `Y in {0,1}`, `rho,v >= 0`.
The operational meaning still requires a valid reset/draft contract and an
appropriate success gate. Those capabilities are not implemented here.

For the stated confidence construction ONLY, samples must be prospective,
fixed-size IID within each frozen configuration on the same declared target
population, with correct bounded measurements. Between A/B sample batches,
independence is unnecessary for a union-bound guarantee. Within-batch IID and
matching future execution marginals are extra assumptions, not established for
the old four-trial archive. A fixed pair/stratum is primary; multiple selections
need a simultaneous allocation declared before sampling. Optional stopping
needs a separate confidence-sequence or prespecified error-spending argument.

## Frozen derivation targets

1. Prove L is nonincreasing in q using `Q_F <= 1` and `rho >= 0`.
2. A valid upper CDF envelope yields a lower quantile function. For empirical F
   and `epsilon in [0,1]`, construct its bounded-support CDF upper envelope and
   derive its lower-tail integral, including atoms and q=0/1.
3. For the rectangular simultaneous set in q, c and F, establish the endpoint
   solution `(q_upper,c_upper,F_upper)`. State when this is sharp in that set
   and when coupled additional constraints can make it conservative.
4. Use one-sided Hoeffding bounds for q/c and the conservative two-sided
   DKW-Massart band for F, allocating delta/3 to each component. Do not claim
   that this convenient rectangle is the statistically optimal procedure.
5. Derive a sufficient prospective sample size for a declared empirical margin
   over an independently justified baseline upper bound. Report that it does
   not guarantee the margin occurs and does not make a fixed-n bound anytime.
6. Separately compare retry against A itself: A's cost cancels, and the gain
   `integral_0^q Q_F(s) ds-rho*q-v` need not be monotone in q. Derive its convex
   minimization over a two-sided q interval. Use delta/2 for the two-sided
   Hoeffding q interval and delta/2 for the DKW band in this separate analysis.
7. State exact conditions under which four trials cannot certify positive gain
   with these rectangles, including an optimistic all-good B sample. Do not
   assert a universal four-sample impossibility for all confidence procedures.

## Finite verification fixed before execution

Use exact rational arithmetic on support `{-1/4,0,3/4,1}`. Enumerate all empirical
distributions with four equal atoms and all candidate population distributions
whose probabilities are multiples of 1/8. Use `epsilon={0,1/4,1/2,3/4,1}`,
`q={0,1/8,...,1}`, `c_upper={0,1/8,1/4}`, `rho={0,1/16}`, `v={0,1/64}`.
Verify the CDF-envelope lower-tail identity, stochastic order, q monotonicity,
rectangular minimum and the gain-minimizer formula against independent finite
enumeration. The candidate grid contains every constructed envelope endpoint;
this checks equality for the enumerated sets, not a new distributional theorem.
Include a strict counterexample to substituting q_upper into the gain formula.

No Monte Carlo coverage estimate. Statistical coverage comes from the explicitly
stated concentration results and union bound, conditional on their assumptions.
Display confidence radii and prospective planning tables at delta=0.05 and
Cmax=1/4. For generic margin planning use rho=0 and target margins 0.02/0.05/0.10;
show one fixed pair and a simultaneous four-configuration allocation. For the
optimistic same-A gain threshold use rho=v=0 and declared failure fractions
1, 1/2, 1/4, 1/10. These are design scenarios, never estimates from the archive.

Use Python standard library only. Persist protocol, proof, source, exact finite
results, a source manifest and a normal HeptaRuntime operator checkpoint. Stop
when the proof obligations and small checks are complete; do not expand this
into another training campaign or rewrite earlier experiment evidence.
