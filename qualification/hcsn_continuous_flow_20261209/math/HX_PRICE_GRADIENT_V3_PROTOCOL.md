# Full finite-maturity HX price sensitivities: v3 fixed protocol

User date: 2026-12-09. Written before executing the new evaluator or checks.
This is a separate increment; original, v1 and v2 sources and results remain
unchanged. The v2 Colab qualification proceeds independently.

## Implemented map

Compute the full finite-maturity equity price and derivatives with respect to
the nine parameters r, delta, sigma, total annual coupon, aggregate principal,
maturity, recovery, tax benefit and liquidity premium. Use forward-mode chain
rules, the independently checked explicit boundary gradient and explicit
Gaussian-CDF integral derivatives. No parameter finite differences are used
to implement the evaluator.

Two input semantics must be distinct:

1. Fixed log-margin x: x is independent of the nine financial parameters.
2. Fixed physical V: x=log(V/b(theta)); dx/dtheta=-b_theta/b.

The near-boundary evaluator uses the same eight-node mapped Volterra rule and
the harmonic cutoff/quintic blend of v2. Parameter derivatives must traverse
the moving quadrature nodes, source, kernel, cutoff and blend weights. The
general-domain evaluator retains the complete finite-maturity closed
resolvent. Every path is differentiated as one numerical program.

## Fixed validation cases

Base parameters match the historical source:
r=.08, delta=.02, sigma=.23, coupon=6.39, principal=61.68, recovery=.6, tax=.27.
The six (maturity, liquidity) pairs are
(.02,.01), (.2,.01), (1,.01), (2,.02), (10,.01), (.02,.2).
The last pair is the previously diagnosed invalid smooth-fit candidate and
must retain its genuine negative continuation values.

Fixed-log-margin points:
1e-8, 1e-5, 0.75*baseline_harmonic_cutoff, .02, .1, 1, 2.
The numerical x selected from the baseline cutoff is held fixed when taking
reference parameter derivatives.

Fixed-physical-value points use baseline margins:
1e-5, 0.75*baseline_harmonic_cutoff, .1, 1.
Each physical V is computed once and then held fixed for every derivative.
Additional fixed-V stress points at margins 1e-8, 1e-12 and 1e-14 are retained
as diagnostics without the main accuracy gate: float64 uncertainty in b can
dominate a physical distance extremely close to b. Report the actual
high-precision margin and the evaluator's margin for these cases.

## Independent oracle and gates

Use mpmath at 80 digits and the original general-domain closed resolvent,
recomputing the boundary for every perturbed parameter. mpmath.diff is an
independent validation tool, not the implementation. Retain all nine
parameter derivative errors, price errors and x-derivative errors.

Main-case normalized absolute price error must be <=2e-9; every normalized
parameter and x-derivative error must be <=2e-7, normalized by 1+abs(reference).
Also report relative errors when meaningful. No case, margin or gate is
changed after seeing results.

Check the fixed-V chain rule against the fixed-x evaluation at the same
numerical margin. This checks input semantics in addition to the independent
high-precision price/parameter oracle. Record the valid numerical scope;
do not claim arbitrary extreme parameters are stable or every positive
smooth-fit root is an admissible optimal equity.

This is forward-mode differentiation. It is not gradient-free learning,
full-network BP replacement, a new global financial solution, or a task
accuracy/training-speed result.
