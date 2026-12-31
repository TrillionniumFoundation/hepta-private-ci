# Nonuniform positive memory with a finite all-time error bound

This implements the positive Q4 construction from the fixed theta-theory source
[reciprocal-variable-step.zh.md](https://github.com/TrillionniumFoundation/theta-theory/blob/e4b4c6c98d03f48c19346fd45a35422c6e1a1f6f/program/clock-audit-20261228-1173/geometry/reciprocal-variable-step.zh.md).
It returns the existing `PositiveMemory` type, preserving its impulse, constant
drive, and separately named low-pass state semantics. No new readout optimizer
or model activation path is introduced.

## Construction

For A in [8,48], define b=pi²/2, H(x)=log(2 cosh(x)),
U(x)=A+c-H(x), and phi'(x)=(U(x)-log(U(x))/2)/b. Choose c in
[10,11] so phi(A) is a half-integer, and solve phi(x_k)=k for all
integers strictly between -phi(A) and phi(A). Then

    lambda_k = rho² exp(2 x_k)
    w_k^0 = 1 / (pi cosh(x_k) phi'(x_k))
    w_k = w_k^0 / sum_j w_j^0.

The constructor uses numerical quadrature and bracketed scalar root solving.
It reports actual node residuals. The source's asymptotic O(exp(-A)) statement
does not supply a numerical tolerance for a particular finite A. The verifier
below bounds the actual stored parameters, even when their nodes are imperfect.

## A finite all-time bound

The target r(t)=erfcx(rho sqrt(t)) is a positive mixture of exponentials with
total mass one. Write g(t)=sum w_j exp(-lambda_j t), with positive finite stored
rates and weights, S=sum w_j, and z=log(t). For any exponential mode,

    d²/dz² exp(-lambda exp(z)) = (u²-u) exp(-u), u=lambda exp(z),
    sup_{u>=0} |(u²-u)exp(-u)| = M
        = (2+sqrt(5)) exp(-(3+sqrt(5))/2) < 1/3.

The extrema follow by differentiating the polynomial times exponential.
Dominated differentiation is valid because the spectral measure is finite and
these first and second log-time derivatives are bounded. Consequently the error
E(z)=r(exp(z))-g(exp(z)) satisfies |E''(z)| <= M(1+S).

Suppose interval evaluations at ordered nodes z_i enclose E(z_i), their largest
absolute endpoint is e, and the largest adjacent gap is h. The ordinary linear
interpolation remainder yields

    sup_{z_0<=z<=z_n}|E(z)| <= e + M(1+S)h²/8.

This is a bound between nodes; a sampled maximum alone would not provide it.
The two omitted tails have explicit bounds, with t_-=exp(z_0), t_+=exp(z_n):

    sup_{0<=t<=t_-}|r(t)-g(t)|
        <= |1-S| + 2 rho sqrt(t_-)/sqrt(pi) + t_- sum_j w_j lambda_j;
    sup_{t>=t_+}|r(t)-g(t)|
        <= max(1/(rho sqrt(pi t_+)), g(t_+)).

The first uses 1-r(t)<=2 rho sqrt(t)/sqrt(pi) and
1-exp(-lambda t)<=lambda t; the second uses positivity, monotonicity, and the
Gaussian integral bound r(t)<=1/(rho sqrt(pi t)). The maximum of these three
bounds controls the entire nonnegative time axis. At zero the mass mismatch is
retained rather than silently assuming that rounded weights sum to exactly one.

## Numerical enclosure and its trusted base

`uniform_error_enclosure` interprets each stored binary64 rate/weight as its
exact real value and uses a private mpmath interval context. It does not call
experimental interval `erf`/`erfc`. For x<=8 it encloses the convergent erf power
series with an alternating remainder after the terms decrease. For x>8 it uses

    erfcx(x) = (1/(sqrt(pi)x)) integral_0^infinity
               exp(-v) exp(-v²/(4x²)) dv.

Taylor's theorem for the second exponential gives the alternating expansion
with its next-term bound after integration. Only elementary interval arithmetic,
exp, square root and pi are required. Modes beyond lambda*t>80 are bounded by
[0,exp(-80)] instead of discarded. All JSON upper bounds are rounded outwards.

The mathematical bound concerns the exact function represented by stored
parameters. Future binary64 state propagation, an HIA kernel, parameter changes,
and state migration need their own numerical bounds. The qualification also
compares the interval reference against 140-digit mpmath values. mpmath's
elementary interval implementation is a trusted dependency, not a formally
verified arithmetic implementation.

## Reproduce and interpret

From the repository root, with NumPy, SciPy and mpmath installed:

```text
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m tools.hcsn.theta_variable_projection_20261230.qualify --output /path/to/new-results
```

The protocol is fixed before evaluation. Q4 uses stated A values. A uniform
log-grid from the existing geometric quadrature family is given the same mode
count and selects its spacing from 121 declared candidates on a separate
calibration grid. Selection work and direct construction work are reported
separately. The old M5 window constructor is also evaluated at equal A, with
its different state count explicit. This is a kernel approximation comparison,
not a claim about language-model quality or equal-cost training.

Changing spectral rates changes the meaning of every stored state coordinate.
A live state must be reconstructed from retained history, migrated with a
measured residual, or explicitly reset. Reusing the old state vector by index
does not preserve the old convolution.
