# Reflected parameter JVP v2: unchanged-roster numerical correction

Written before executing v2. The original 108 active +72 age cases, all
eight derivative directions, four channels and every gate remain unchanged.
The v1 source and 8991-comparison result are frozen, including all 27 relative
failures. This is not a reclassification of small reference values as zero.

Read-only diagnosis found four numerical sources:

1. U_y near the lower wall subtracts O(1) terms to produce O(1e-10).
2. A once-rounded physical midpoint need not be the exact binary64-input
   midpoint; y-(b+L)/2 can lose its actual O(1e-17) displacement.
3. Large k(L-b) makes true U_b/U_L tails O(1e-18) to O(1e-26); differentiating
   affine and correction terms separately can erase these derivatives.
4. The low-r stable age-C value representation can still cancel O(.1)
   geometry derivatives to produce O(1e-11).

Use compensated linear geometry, a small-centered-argument sinh form,
and analytic first-order U_b/U_L/U_y/U_c primitives. Preserve the stable
small-r forward derivatives for D and r. Apply corresponding analytic
age-C and cost geometry/age partials, including all input-coordinate chains.
This is an analytic primitive JVP, not a claim to differentiate every
underlying rounded instruction literally.

Independent pre-execution review found that the direct difference
s_u*U_L(a)-U_L(b) would still cancel O(1/r) terms at small r. Before the
first v2 execution, rewrite it as
expm1(-r*u)*U_L(b)+s_u*exp(-w)*(-expm1(-v))^2/(r*Q^2).
Here v=k(a-b), w=k(L-a), Q=1+exp(-k(L-b)); the cost uses u=d.
This keeps both the low-r regime and the large-geometry exponential tail
without changing the function, roster or gate.

No oracle/gate/roster changes, no finite-difference implementation, no
clipping, no Torch and no cloud allocation. Reuse the independent 80-digit
hyperbolic oracle. Re-verify v1 source identities before v2 execution.
The root agent schedules the short Linux run outside quiet timing.
