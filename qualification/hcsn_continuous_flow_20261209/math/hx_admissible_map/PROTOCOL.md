# HX sufficient-domain parameter map: pre-execution protocol v1

No numerical qualification has been run when this protocol is first written.
This package implements the smooth sufficient family in
`hx_domain_preserving_parameterization.md`; it does not characterize the full
HX admissible domain or change the historical five-sufficient / one-refuted /
one-undecided labels of the seven previously audited financial cases.

## Frozen scope and source dependencies

The differentiated coordinates are **C, zeta, z_alpha only**. Each call fixes
r, delta, sigma, maturity, tax, liquidity and epsilon. Outputs are P, alpha,
b and R, with a complete 4 by 3 Jacobian and directional JVP. No derivative
with respect to the fixed physical shape or epsilon is implemented or claimed.
Positive C and zeta are physical coordinates, not unconstrained logarithms.
No network, task data, fitting or remote compute is involved.

The candidate reuses `../hx_exact_reference.py` only for finite-maturity
weighted first-passage moments. Its required SHA256 is
`076a03c558e1667c4ac68c3f2675b4d14bb056ac01610316018195963664ae18`.
The mathematical note read before implementation has SHA256
`8ec1ac27f24eb4dfc49023ebe49c705abad67eb309ca75d08355cdc0c79c0838`.
All package files and the external numerical source are pinned in a manifest
before execution. Public placement is `math/hx_admissible_map/`, with the
existing `hx_exact_reference.py` as its math-directory sibling.

## Candidate map and analytic derivative

Write u=(sqrt(n_C^2+epsilon^2)-n_C)/2 and
v=(sqrt(n_C^2+epsilon^2)+n_C)/2. Compute the small member of this pair by the
epsilon-squared rational identity, not subtraction. Then

    P = m (zeta + C u)/J,   N = zeta + C v,
    p = P/m,   g = C/(m q),   M_h = p g/(p+g),
    H = m A0 M_h,   alpha = sigmoid(z_alpha) H/(N+H),
    b = N/(A0 + alpha I_G/m),   R = alpha b/m.

The harmonic mean is evaluated by a ratio branch to avoid an unnecessary
large product. The sigmoid derivative uses exp(-abs(z))/(1+exp(-abs(z)))^2,
not a subtraction from a rounded sigmoid value. There is no clipping or
replacement of a nonpositive numerator.

For a stable coupled alpha derivative let x=zeta/C, k=1/(mq), K=mA0,
pbar=(x+u)/J, h=k pbar/(pbar+k), and n=x+v. The exact derivative is

    alpha_x = sigmoid(z_alpha) K k (k n_C/J - pbar^2)
              / ((pbar+k)^2 (n+K h)^2).

Consequently alpha_C=-(x/C) alpha_x, alpha_zeta=alpha_x/C, and
alpha_z_alpha=sigmoid_prime(z_alpha) K h/(n+K h). This reduction avoids
subtracting nearly equal C- and zeta-scaling terms in the quotient rule.
P_C=m u/J, P_zeta=m/J and P_z_alpha=0. N_C=v and N_zeta=1.
The b and R derivatives include the complete alpha dependence; for R the
positive identity N-R I_G=N m A0/(m A0+alpha I_G) avoids another cancellation.
The candidate uses explicit algebraic first derivatives, not autodiff or
finite differences. A JVP applies this Jacobian in the declared coordinate
order and is checked against a separately differentiated directional oracle.

## Predeclared finite roster

`ROSTER.json` defines five fixed physical shapes crossed with nine coordinate
and epsilon rows, for **45 mandatory main cases**. It includes short and long
maturity, zero tax and liquidity, high tax, low and high diffusion, C and zeta
scales from 1e-8 to 1e8, z_alpha from -20 to 20, and epsilon 1e-3 or 1e-6.
These are finite qualification points, not a whole-domain proof for the
surrounding box.

Four separate pressure cases exercise sigmoid saturation, sigmoid underflow,
recovery underflow and output overflow. They are outside the qualified main
roster. Their exact-arithmetic family must still satisfy the strict domain,
while a deliberate numerical-admission rejection is recorded as an expected
representability limitation. A pressure rejection does not relabel a
financial case, and it is not counted as a successful evaluation of that point.
The API must fail closed if finite positive values or the final strict
inequalities cannot be represented; no numerical floors or clipping are added.

## Independent 80-decimal oracle

The oracle does not import or call the candidate or the existing HX kernel.
It reconstructs the Gaussian-CDF integrals with mpmath at 80 decimal digits.
For I_G it uses the algebraically independent stable wave numbers
-2 liquidity/(d_r+d_q) and (d_r+d_q)/sigma^2. At the exact zero wave number it
uses the removable Gaussian first-moment formula. It uses A0=delta/(eta-1),
the unsimplified positive/negative numerator construction, and reconstructs
the boundary numerator as (P/m)J+C n_C.

Oracle derivatives are complex-contour Cauchy coefficients, not a finite
difference of float64 outputs. Use 64 and 96 equally spaced contour nodes;
for a C or zeta derivative, radius is that positive coordinate divided by 8;
for z_alpha the radius is 1/8. The two resolutions must agree in the scaled
metric below within 1e-35, and their normalized imaginary residues must be
below 1e-35. For the positive-coordinate contours the map is analytic at least
to radius half the coordinate: perturbed positive terms lie in a sector of
half-angle pi/6; positive sums and the harmonic combination remain in that
sector. The argument of H/(N+H) is bounded by pi/3, so alpha has positive real
part and A0+alpha I_G/m cannot vanish. The real logit is fixed in those
contours. For the logit contour of radius 1/2, the sigmoid has positive real
part and no pole; the same positive denominator argument applies. The actual
radius is a quarter of these radii. All four output derivatives are computed
from the same contour evaluations. The 64/96-node agreement is a numerical
consistency check, not an interval-enclosed error bound.

Two independently differentiated directional oracles use directions
(C/3,-zeta/4,0.2) and (-C/5,zeta/6,-0.3), with scalar-contour radius 1/8 and
the same 64/96 node convergence check. These test the complete composition,
including simultaneous P and alpha changes.
For scalar radius 1/2 the largest relative positive-coordinate perturbation
is 1/6 and the largest imaginary logit perturbation is 0.15; the resulting
sector bounds again keep the composed alpha and final denominators away
from zero. The actual directional contour is within this analytic region.

## Fixed gates and diagnostics

For y in (P,alpha,b,R), use relative value error
abs(y64-y80)/max(abs(y80),1e-300) <= 5e-10.
For coordinate j use s_j=(C,zeta,1)_j and scaled derivative error
abs(J64-J80)*s_j/max(abs(y80),1e-300) <= 2e-9.
Where abs(J80)*s_j/max(abs(y80),1e-300) >= 1e-7, also require relative
derivative error <= 2e-7. This predeclared signal threshold avoids pretending
relative error is informative for a structural zero or an imperceptibly
small derivative. All entries, including small ones, remain in the report.
JVP error is abs(JVP64-JVP80)/max(abs(y80),1e-300) <= 2e-9.

Every main case must satisfy, in both float64 and 80-digit arithmetic:
P>0, N>0, b>0, 0<alpha<1 and 0<R<M_h<min(P/m,C/(mq)). The full intermediate
inequality chain from the proof is also checked in 80-digit arithmetic;
intermediate float64 equalities caused by sub-ulp denominator changes are
reported and are not confused with failure of the final strict domain.

Check the exact homogeneity identity J*(C,zeta,0)=(P,0,b,R), using scaled
error <= 5e-12, and require the structural P derivative with respect to
z_alpha to be exactly zero in the candidate. Record the range of n_C,
strict-domain safety ratios, and scaled Jacobian magnitudes as a finite
conditioning envelope. Do not turn these finite measurements into a global
conditioning claim.

Before execution, add an integration diagnostic on these same 45 points.
Independently treat the returned P and alpha as exact binary float64 values,
and use the oracle's 80-digit moments to reconstruct
N_materialized=(P64/m)J+C64 n_C, b_materialized and R_materialized. Record the
numerator sign, relative differences from the latent-coordinate N/b/R, and
the final sufficient recovery inequalities. This is a diagnostic, not an
additional pass gate or a change of roster. It distinguishes evaluating the
composed coordinate map from storing P separately and then invoking a
financial-parameter HX entry. A small smoothing epsilon and large C can
amplify rounding of P in the latter path. Passing the map's gates does not
establish lossless interoperability with that separately materialized path.

All main cases are retained, including exceptions and gate failures. The
result is written create-only. No tolerance, roster, source or coordinate
choice may be changed after observing this run. A later repair must use a
separate version and retain this first result. Independent pre-execution
review is required before the manifest is frozen and the first run starts.
