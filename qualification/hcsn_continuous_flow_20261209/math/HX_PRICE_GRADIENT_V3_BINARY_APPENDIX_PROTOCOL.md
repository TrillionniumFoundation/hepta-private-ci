# Exact-binary input appendix: fixed diagnostic protocol

Written after independent review of the frozen v3 results and before executing
this appendix. No original source, protocol, result or gate is changed.

Re-evaluate all 84 frozen v3 input cases using 80-digit arithmetic with every
financial input and the supplied x or V converted by mp.mpf(float), preserving
the exact binary64 value. The original oracle used mp.mpf(str(float)), which
instead represents the nominal shortest decimal. Retain both references.

Compute all nine reference parameter derivatives at the exact binary64
parameter point. Do not cast perturbed mpmath parameter values back to float.
Compare against the frozen forward-mode results without re-running or
changing their evaluator.

For fixed V decompose the margin discrepancy into:
(1) arithmetic in forming log(V/b_float),
(2) b_float versus the exact-binary-input high-precision boundary,
(3) exact-binary versus nominal-decimal input semantics.
Their signed sum must reproduce the original total margin discrepancy.

Report price, x-derivative and all nine parameter errors against both
references, separately for the original main and stress cases. This appendix
does not alter the main gates or relabel the original 39% stress result.

Also document that J is differentiated as an analytic integral primitive.
Its numerical evaluator contains series, asymptotic, quadrature and clipping
branches; the JVP is not literal differentiation of every such floating-point
branch. The outer GL/cutoff/blend computations are differentiated together.
