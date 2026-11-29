# Preserved numerical rejection before held evaluation

The first version of the direction-repair experiment terminated on its fixed training-side numerical gate. It produced no all-parent candidate seal and did not open this round's historical held arrays. The failed source and protocol remain immutable.

## Why these directions were attempted

The previous embedding-target SVD basis retained less than .4% of the actual target CE gradient's energy. Two prospective methods were specified: a supervised shared LDA metric with no task derivatives, and a derivative-assisted method using one exact target gradient, its SVD16 directions, and a local categorical-Fisher quadratic. Both retained the same 32 centered full-head probes, .20 parent-norm radius, and original quality thresholds. Previously fitted BP heads were to be copied, not retrained.

The derivative-assisted method is not gradient-free. Its predeclared local quadratic minimizes `g.a + .5*a.T*(Fnew+.002I)*a` on the intersection of a weight-norm ball and the old-output KL ellipsoid `.5*a.T*Fold*a <= .01`. The latter is a local approximation to old-output KL, not a guarantee for retained-label NLL or accuracy. Both actual quality gates remain necessary.

The nested dual solver has separate nonnegative radius and KL multipliers. For fixed KL multiplier, the ball-constrained SPD quadratic has a unique optimum; increasing the KL penalty makes its old quadratic nonincreasing. The two-variable KKT solution is therefore obtained with an inner ball root and an outer KL root. A two-dimensional case with both constraints active has independent exact solution `sqrt([11/15,4/15])`; the numerical solution differs by at most 2.23e-16. This certifies that small quadratic calculation, not the nonlinear network.

## Actual failure and diagnosis

For parent 137, the declared probe step is `.02 * ||W0|| = .1865360814`. The projected target-gradient error of its secants is **.01935835**, above the unmodified .01 maximum. The process exits at this gate, before Fisher solving or held evaluation. It does not increase the tolerance or reduce epsilon in place.

A separately recorded, read-only training diagnosis recomputes the rejected calculation and compares it with the original graph's analytic two-sided JVP. The full secant Jacobian relative error is .01307363. Exact JVP contraction agrees with the analytic task gradient to relative error 6.10e-15. In the most sensitive proposed direction, the nominal 2%-of-weight-norm perturbation is **20.78% of a projected embedding's norm**. A small global weight step does not imply a small local normalization perturbation.

This explains why the same secant step worked accurately on the low-sensitivity embedding basis and fails on the task-relevant directions. It is evidence for using the exact graph derivative in the already derivative-assisted method, rather than relabeling a failed finite difference as accurate.

## What executed

The failed fit executed 64 full-training finite probes and one explicit analytic head-gradient evaluation on parent 137: 32 probes for LDA and 32 for the gradient basis. The LDA arm's temporary first-parent selection was still in memory when the process exited and was not published. Parents 311 and 557 were not completed. No selected head archive or quality result exists for this version. The failed process wall duration was not captured and is reported as unavailable, not reconstructed from tool wait time.

The diagnosis added 32 finite probes, one analytic head-gradient evaluation, and 16 analytic JVPs, taking 1.1223 seconds. These are additional diagnostic costs, separate from the failed fit and any later protocol.

`ROUND3_PROTOCOL.json` SHA-256 is `0ece8acb945db123ab57ca7f512a5e5f9e3218d531a029793b67d2fb363f4cb7`. `ROUND3_FAILURE_DIAGNOSIS.json` and `NUMERICAL_V3.json` preserve the failure and the quadratic validation. The source files are `round3.py`, `round3_methods.py`, `radius_exact.py`, and `diagnose_round3_failure.py`.

## Final-byte admission is a separate requirement

`radius_exact.py` represents each finite F32 word as its exact dyadic integer coefficient at a common power of two. It checks `25 * sum((candidate-parent)^2) <= sum(parent^2)` with integer arithmetic. Every proposed scale is rounded to F32 first. If it exceeds the hard radius, the original delta scale is multiplied by `1-2^-20`, up to eight times, always recalculating from the original parent. The selected bytes are checked again after serialization. No hard-radius tolerance is introduced.

A subsequent version must have a new protocol and source seal. It may keep the 32 finite probes as diagnostics and compile the derivative-assisted method from exact JVPs, with their costs explicit. The original rejection remains a failure. LDA can then complete its unchanged three-parent protocol. All later held checks remain exploratory on already known actors, and target classes were already seen by the original parent.
