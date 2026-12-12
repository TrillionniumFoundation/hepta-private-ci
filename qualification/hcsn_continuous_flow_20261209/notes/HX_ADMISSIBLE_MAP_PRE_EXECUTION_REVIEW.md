# Independent pre-execution review: sufficient-domain parameter map

Reviewer: `/root/editing_literature`, 2026-12-10 UTC.

**Decision: approved to freeze the reviewed implementation and perform its
registered first qualification.** This is a source/protocol review, not a
numerical pass. The reviewer has not imported the candidate, evaluated an
oracle or run a qualification. The exact reviewed source identities are below.

| File | SHA256 |
|---|---|
| `hx_admissible_map/PROTOCOL.md` | `8a980e8598220353cb9916126197e49d18db2b3f5844a1bab8a05a1a8ecd4ac6` |
| `hx_admissible_map/ROSTER.json` | `db1f143dd1994d7f280cc468d5d20030922732eff7e4416df6bae34744d70781` |
| `hx_admissible_map/admissible_map.py` | `dad3ac83ad9c8cf9a72e12eee74256e8f0eb109d9dcf74eb409d7e61e3113afa` |
| `hx_admissible_map/oracle.py` | `4b0a4bcece591b9da5151e82805b45e3a2e01caab653be1b5296cbac6cafad17` |
| `hx_admissible_map/qualify.py` | `a0469526b7434accb31abcc5d89ec62a40321739852e4f73a34d76216e9cb0c9` |
| `hx_admissible_map/README.md` | `c325638bf227e7406e7ff4594fede5199f939a07b1e44263c8ac71c912c98c41` |

The required numerical dependency remains the protocol's pinned
`hx_exact_reference.py`, SHA256
`076a03c558e1667c4ac68c3f2675b4d14bb056ac01610316018195963664ae18`.

## Protocol and differentiated scope

The proposed API differentiates only `(C,zeta,z_alpha)` while fixing the six
physical shape parameters and positive smoothing epsilon. Its four outputs are
`(P,alpha,b,R)`, with a 4 by 3 Jacobian and directional JVP. `C` and `zeta` are
positive physical coordinates, not logarithmic coordinates. This is an explicit
subset of a future complete parameter-field interface; no omitted physical
parameter derivative should be inferred from the three-coordinate result.

The 45 mandatory main cases form the predeclared five-shape by nine-coordinate
Cartesian product. Four separately declared pressure cases are expected
numerical-admission rejections. Rejection is a representability finding, not
successful evaluation and not evidence that the exact-real sufficient domain
is invalid. The main cases may not be dropped or reclassified as pressure
cases after numerical results are observed.

## Independent analytic derivative check

Set `u=(sqrt(n_C^2+epsilon^2)-n_C)/2` and
`v=(sqrt(n_C^2+epsilon^2)+n_C)/2`, so `v-u=n_C` and `u*v=epsilon^2/4`.
Computing the smaller term using the rational identity avoids destructive
cancellation while preserving the exact family.

With `x=zeta/C`, `pbar=(x+u)/J`, `k=1/(m*q)`, `K=m*A0`,
`h=k*pbar/(pbar+k)` and `n=x+v`, the recovery coordinate reduces to

\[
\alpha=s(z_\alpha)\frac{Kh}{n+Kh}.
\]

Since `h'=k^2/[J*(pbar+k)^2]`,

\[
h'n-h=\frac{k[k(v-u)/J-\bar p^2]}{(\bar p+k)^2}.
\]

The protocol's cancellation-reduced `alpha_x` follows directly. Its coordinate
chain is `alpha_C=-(x/C)*alpha_x`, `alpha_zeta=alpha_x/C`; the logit derivative
is `s'(z_alpha)*K*h/(n+K*h)`. All three expressions are correct. The exact
homogeneity identity is `J_map*(C,zeta,0)=(P,0,b,R)`; the notation here uses
`J_map` for the Jacobian, distinct from the scalar boundary moment `J`.

The remaining derivatives require the complete alpha chain:

\[
b_j=\frac{N_j}{A_0+\alpha I_G/m}
-\frac{N(I_G/m)\alpha_j}{(A_0+\alpha I_G/m)^2},
\]

\[
R_j=\frac{\alpha}{mA_0+\alpha I_G}N_j
+\frac{N m A_0}{(mA_0+\alpha I_G)^2}\alpha_j.
\]

The second expression uses the positive identity from the protocol and avoids
forming a small difference between `N` and `R*I_G` numerically.

## Domain and complex-oracle review

The harmonic lower bound is strictly below both positive arguments in exact
arithmetic. Together with the positive numerator construction and
`alpha=sigmoid(z_alpha)*H/(N+H)`, it proves the strict recovery chain. The
proposed final-domain checks, separate from sub-ulp intermediate inequalities,
are appropriate. For an extreme sigmoid underflow pressure case, 80 decimal
digits need not resolve an intermediate difference of relative order
`exp(-1000)`; that does not contradict the algebraic strict inequality. The
protocol requires the full 80-digit intermediate chain on the main roster,
where such distinctions must remain part of the numerical qualification.

The oracle's two `I_G` wave numbers are independently equivalent to the original
ones because `(d_r-d_q)/sigma^2=-2*liquidity/(d_r+d_q)`. The exact zero-liquidity
limit requires the removable first-moment expression, not division by zero.
Reconstructing `N=(P/m)*J+C*n_C` independently is a useful cancellation-sensitive
check against the candidate's positive expression.

The Cauchy contour derivative design is independent of candidate analytic
derivatives and finite differences. Its no-pole rationale can be made stronger
than merely saying that perturbed coordinates have positive real parts:
within radius half of a positive coordinate, each positive affine term lies
in the sector `|arg|<=pi/6`. The harmonic combination lies in the same sector;
the ratio `H/(N+H)` has argument at most `pi/3`, so alpha has positive real
part when the logit is held real. Thus the final boundary denominator cannot
vanish. The actual contour radius is one eighth of the coordinate. The
logit-only contour stays far from sigmoid poles, and the two directional
contours have still smaller relative coordinate perturbations and bounded
logit imaginary part.

For an analytic scalar function in radius `R`, the exact N-node Cauchy
coefficient has alias error bounded by

\[
\frac{M_R}{R}\frac{(\rho/R)^N}{1-(\rho/R)^N},
\qquad M_R=\max_{|z|=R}|f(z)|.
\]

The ratio `rho/R<=1/4` gives a plausible precision margin for the proposed
64/96-node `1e-35` scaled agreement gate. This is a rationale for the fixed
test, not a proof of its measured outcome or a substitute for a bound on
`M_R`. Agreement of two numerical resolutions and a small imaginary residue
are consistency checks, not an interval-enclosed error bound for the oracle.

## Materialized-parameter integration diagnostic

The author identified a further pre-execution conditioning issue, confirmed
independently in this review. Computing the positive latent numerator
`N=zeta+C*v` and returning a separately rounded float64 `P` does not guarantee
that a later financial kernel reconstructs the same numerator from that
materialized parameter. The identity `(P/m)*J+C*n_C` can lose a small positive
remainder when the two large terms cancel. Relative accuracy of `P` alone does
not control relative accuracy of this remainder or the re-inferred boundary.

The requested diagnostic uses the same 45 fixed points and an independent
80-digit reconstruction from the exact binary values of returned `P`, `alpha`
and physical `C`. It reports the reconstituted `N`, `b` and `R`, the sign and
final recovery domain, and deviations from the latent map. No clipping or
post-execution change to primary gates is permitted. This is a separate
integration contract: a successful latent-coordinate map test does not by
itself show that sending only its rounded financial parameters into an existing
HX pricing entry preserves the bound or the original smooth-fit root.

## Completed implementation review

The candidate implements the reviewed three-direction algebra directly. It
uses `hypot` plus the rational small-member formula, a ratio-based harmonic
lower bound, and the stable sigmoid derivative `exp(-abs(z))/(1+exp(-abs(z)))^2`.
Its complete Jacobian includes both alpha paths into `b` and `R`. It rejects
nonrepresentable positive outputs, invalid strict final recovery inequalities
and nonfinite Jacobians. Pressure rejections are separately labeled and cannot
be added to the numerically evaluated domain.

The independent oracle imports neither the candidate nor the original HX
kernel. Its direct Gaussian integrals use the correct independent `I_G` wave
numbers, the removable exact-zero case, and `delta/(eta-1)` for `A0`. It
reconstructs the original financial numerator rather than reusing the
candidate's positive numerator expression. Its complex map remains analytic
on the specified contours. All 64/96 derivative components and their imaginary
residues are checked. Both JVP directions are formed once as binary floats;
candidate and oracle receive those same exact-binary directions.

The gates and row structure match the protocol. Every Jacobian entry is checked
by a scaled gate, and sufficiently large reference signals also receive the
declared relative gate. Every failed main case remains in the Cartesian roster.
The strict homogeneity and exact structural-zero checks have the declared
coordinate/output order. Source/manifest checks are required before the run.

The following changes arose in the independent pre-execution review:

1. The no-pole explanation was strengthened to the sector argument above;
   numerical 64/96 agreement is explicitly not an interval-enclosed error bound.
2. The candidate-domain gate originally trusted the candidate's own Boolean
   success field. It now reconstructs `p`, `g`, the harmonic bound and the
   finite/strict inequalities from returned values and physical inputs. The
   self-reported field has a separate consistency check.
3. Summary failures now preserve the complete accumulated records and mark the
   overall result failed. Nonfinite float observations are explicitly encoded
   in valid JSON rather than erasing evidence during serialization.
4. Before any numerical run, the materialized-parameter integration diagnostic
   was added on the same 45 points. It uses independent 80-digit moments and
   exact binary returned `P`/`alpha` values; preserves the numerator sign and
   recovery-domain result; and remains explicitly outside the primary gates.

The final code and protocol containing these changes were re-read. The fixed
45 main cases, four pressure cases and numeric error thresholds were not
changed during review. No numerical qualification is claimed by this document.
