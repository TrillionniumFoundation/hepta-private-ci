# Boundary-inclusive He–Xiong value channels

## Model and source

The source is He and Xiong, *Rollover Risk and Credit Risk*, Journal of Finance
67(2), 391–430 (2012), DOI
[10.1111/j.1540-6261.2012.01721.x](https://doi.org/10.1111/j.1540-6261.2012.01721.x).
The [author's final article](https://www.princeton.edu/~wxiong/papers/rollover.pdf)
gives debt in Eq. (8), the default boundary in Eq. (12), and equity in Eq. (A7).
Its equity has value matching and smooth pasting at endogenous default. Debt
uses discounted first passage. There is no independent vanilla-put channel
sharing both equity boundary conditions. Reset and neural coupling require
additional dynamics.

This implementation extends the frozen R22 continuation profile to its boundary.
The nine physical coordinates retain the same admissibility box. In particular,
liquidity remains in `[0.002, 0.04]`. The new state domain is `0 <= x <= 0.6`,
where `x = log(V / b)`. The five returned channels and ten tangent coordinates
retain R22 order: boundary, equity, hit probability, discounted hit, debt;
`r, delta, alpha, tax, coupon, principal, sigma, liquidity, maturity, x`.

## Exact initial-value representation

Write `D = sigma^2 / 2`, `mu = r - delta - D`, and

\[
\eta=\frac{\sqrt{\mu^2+4Dr}-\mu}{2D},\qquad
\gamma=\frac{\sqrt{\mu^2+4Dr}+\mu}{2D}.
\]

At the original endogenous boundary `b`, define

\[
g_b(x)=\delta b e^x-(1-\pi)C+d(be^x,m;b)-P/m.
\]

The original equity equation and boundary conditions become

\[
D E''+\mu E'-rE=-g_b(x),\qquad E(0)=E'(0)=0.
\]

Variation of constants gives, for any finite continuation distance,

\[
E(x)=-\frac1{D(\eta+\gamma)}
\int_0^x\left[e^{\eta(x-y)}-e^{-\gamma(x-y)}\right]g_b(y)\,dy.
\]

This is the same equity solution as the original A7 when `b` is the original
free boundary: uniqueness of the linear initial-value problem establishes
equivalence. The representation is unsuitable at arbitrarily large `x`, where
the growing homogeneous mode magnifies cancellation. Here it is evaluated only
on `0 <= x <= 0.005`. Substitute `y = x t` and use `expm1`:

\[
E(x)=-\frac{x}{D(\eta+\gamma)}\int_0^1
e^{-\gamma x(1-t)}\operatorname{expm1}((\eta+\gamma)x(1-t))
g_b(xt)\,dt.
\]

The implementation applies a fixed 16-point Gauss–Legendre rule. All integrand
parameters, the integration-length factor, and the original `b` remain dual
numbers. Thus differentiation includes the changing integration interval and
all nine physical-coordinate boundary derivatives. At `x=0` the factors
`x` and `expm1(0)` make equity and every first derivative exactly zero in this
floating-point evaluation. No manually imposed zero derivative replaces a
nonzero continuation derivative.

For a direct local check,

\[
g_b(0)=(\delta+\alpha/m)b-(1-\pi)C-P/m,\qquad
E(x)=-\frac{g_b(0)}{\sigma^2}x^2+O(x^3).
\]

R22 already rejects a boundary whose `g_b(0)` is not strictly negative within
its numerical admissibility margin. The leading equity coefficient is positive.
The next derivative is

\[
E'''(0)=\frac{\mu g_b(0)}{D^2}-\frac{g_b'(0)}D.
\]

The quadrature is a numerical evaluation of the exact representation. Its
sampled error and tangent checks are recorded in `VALIDATION.json`; those
checks are not an exhaustive floating-point proof over the nine-dimensional box.

## Risk derivatives must remain nonzero

For `s = sigma sqrt(m)`, `a = mu / sigma^2`,
`zq = sqrt(a^2 + 2(r + liquidity)/sigma^2)`, the existing first-passage formulas
are retained. Their boundary values and right derivatives are

\[
F(0,m)=G(0,m)=1,
\]

\[
F_x(0,m)=-\frac{2\phi(as)}s-2a\Phi(as),
\]

\[
G_x(0,m)=(-a+z_q)\Phi(-z_qs)+(-a-z_q)\Phi(z_qs)
-\frac{2\phi(z_qs)}s.
\]

These derivatives are generally nonzero. Extending `F` or `G` by the absorbing
value one on `x < 0` therefore gives a derivative discontinuity. Equity's
smooth-pasting condition does not remove this fact. This implementation exposes
the correct one-sided risk gradients and rejects negative distances. It neither
changes the first-passage law nor constructs a reset process.

## Existing singularity handling

The R22 `b_function` already writes a divided difference as an integral of its
numerator derivative. It preserves dual sensitivities through the removable
denominator singularity; replacing it with a hard constant limit would be worse.
The lower liquidity bound is unchanged here, so zero-liquidity acceptance is
not newly asserted.

A useful independent identity for future zero-liquidity testing is

\[
J(k,d,s)=\int_0^\infty e^{-kx}\Phi((d-x)/s)\,dx
=\frac{\Phi(d/s)-e^{-kd+k^2s^2/2}\Phi(d/s-ks)}k.
\]

At `k=0`, use `J=M0-k M1+k^2 M2/2+...`, where

\[
M_0=d\Phi(d/s)+s\phi(d/s),
\]

\[
M_1=\tfrac12[(d^2+s^2)\Phi(d/s)+ds\phi(d/s)],
\]

\[
M_2=\tfrac13[(d^3+3ds^2)\Phi(d/s)+(d^2s+2s^3)\phi(d/s)].
\]

Returning `M0` in a small interval discards the nonzero derivative `-M1` with
respect to `k`. The R22 integral representation avoids that mistake.

## Interface and reproducibility

For `x > 0.005`, execution delegates to frozen R22. For the near-boundary branch,
R22 is evaluated at `x=0.005` to obtain its exact declared boundary value,
boundary tangents, and physical-domain checks. This initial implementation
prioritizes reuse of that established contract; it is not a faster evaluator.

`validate.py` independently implements original Eq. (12), Eq. (8), and A7 at
80 decimal digits. It compares 108 value cases across nine sampled profiles,
including state distances down to `1e-12`. It checks all ten derivative
coordinates for 19 cases using high-precision centered differences, exact
zero equity value and first derivatives at zero, nonzero one-sided risk
derivatives, physical-domain rejection, and same-state agreement across the
`x=0.005` implementation interface. The old frozen source files are imported
without modification.

The extension closes the finite financial channel's missing boundary domain.
Moving-boundary probability transport, renewal/reset gradients, neural task
quality and native HIA execution are separate model and runtime questions.
# Provenance note

The near-boundary ODE and Green representation below have an existing project
precedent at commit `0640b7a9b7aa07a98cb56abc32f734222229cc51`, under
`tools/hcsn/native_value_channels_r22_20261102`. Its native implementation uses
an ODE Taylor expansion and C2 blend, while its verifier already uses this
`expm1` Green integral. This note provides the derivation needed to review the
present direct-quadrature implementation; it does not claim a newly discovered
financial formula. See [README.md](README.md) for the precise contribution.

