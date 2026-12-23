# Fixed physical upper wall: executable compatible-cost inverse

The new [coupled boundary construction](COUPLED_BOUNDARY.md) adds a three-cell
equilibrium reference and implicit VJP using this unchanged scalar inverse.
Its separate [qualification](COUPLED_QUALIFICATION.json) covers active, stopped
and contact states; it does not run a probability-grid network or training.

This module executes the stationary fixed-wall construction proved in
[BOUNDARY_COST_SENSITIVITY.md](../reflected_network_20261221/BOUNDARY_COST_SENSITIVITY.md)
and [GLOBAL_COST_RANGE.md](../reflected_network_20261221/GLOBAL_COST_RANGE.md).
The independent review found those derivative and range arguments consistent
with the continuation ODE and delayed intervention rule. The implementation
adds a numerical inverse and checks it against independent calculations.

## Model and interface

`FixedUpperModel` holds the physical upper wall `upper=H`, fixed reset point
`reset=R`, drift, diffusion coefficient `D`, discount `r`, reward slope `Q`
and refractory delay. The diffusion input is `sigma**2/2`, not `sigma`.

```python
from fixed_upper import FixedUpperModel

model = FixedUpperModel()
solution = model.solve_cost(0.2)
fields = model.fields(solution.boundary)
print(solution.boundary, solution.db_dcost)
print(fields.call(model.reset), fields.risk(model.reset))
print(fields.normalized_call_cost_derivative(model.reset))
print(fields.risk_cost_derivative(model.reset))
```

All field arguments are physical positions `x<=H`. The Call field is
centered; `value(x)` is the verified control value `I+C`. The latter is
constant below the intervention boundary. `hitting(x)` is a discounted
first-passage transform, and `risk(x)` is the specified `2h-h*h` source
observable with delayed matching. It is not a vanilla put payoff.

The inverse accepts the full mathematical range `K>Kmin`. A negative cost
can lie in that range, but the repository's positive-cost optimal-control
theorem additionally requires `K>0`. The excluded endpoint `b=R` is used
internally only for its continuous limiting fields. A model with positive
`Kmin` rejects smaller positive costs as well as the endpoint itself.

The exact sensitivities implemented are

\[
K_H'(b)=-a_H(b)[1-e^{-r\tau}h_b(R)],\qquad
\frac{db}{dK}=\frac1{K_H'(b)},\qquad
\partial_KV_{b(K)}(x)=-\frac{h_b(x)}{1-e^{-r\tau}h_b(R)}.
\]

Here `a_H=-C_yy(0)/h_b'(b)>0`, and `h_b=1` in the stopping region.
The spatial curvature at the boundary is its continuation-side trace.
`db_dcost` differentiates the exact implicit equation, rather than the
iterations of the scalar solver.

The normalized Call and Risk also expose exact scalar cost derivatives. At
fixed physical `x,H`, the shape identities are `partial_b C=a_H*(h-1)` and
`partial_b h=-h_b'(b)*h`. In particular, the Call normalization `C(H-b;H-b)`
varies with the cost and its derivative is included. These are derivatives
of local stationary features; they do not differentiate a probability grid.

## Stable evaluation

The two characteristic roots use the product relation to avoid subtraction
of nearby numbers. Exponentials are scaled so their arguments on the active
interval are nonpositive. Near the lower boundary, the Call series starts
at second order and explicitly preserves value matching and smooth pasting.
The distance to the upper wall is computed directly as `H-x`; computing it
as `(H-b)-(x-b)` loses physical distances when the boundary is very negative.
Endpoint decisions likewise compare physical `x` with `H`.

`value(x)` cancels the terms `+Q*b/r` and `-Q*b/r` algebraically before
evaluation; this matters when large costs send the boundary far negative.
The inverse is a bracketed monotone solve in `gap=R-b`. Its residual is
evaluated as the nonnegative cost excess

\[
K_H(R-g)-K_{\min}
=(1-\delta)[I_H(R)-I_H(R-g)]+\delta C(g;H-R+g).
\]

The change of the exponential coefficient in `I_H` uses `log1p/expm1`.
For severe cancellation or an extremely short interval, evaluation switches
to mpmath and doubles working precision from 80 up to 1280 decimal digits.
Success requires agreement at relative `1e-25` between successive precisions;
nonconvergence or a positive result outside binary64 range raises an error.
Two rounded zero values do not count as convergence; an unresolved zero is
escalated and eventually rejected if it cannot be resolved. This also covers
signed value and cost fields. Endpoint intervention values follow the same
precision path when the field family is ill-conditioned.
The lower curvature has the same cancellation check and precision fallback.
The public spatial-curvature interface uses that path consistently, including
negative curvature near the upper wall. A zero-drift exact midpoint has
structurally zero curvature and is handled directly.
Short intervals or strongly separated characteristic roots also route the
Call, slope, value, cost and hitting deficit through checked high precision;
this avoids repairing a tiny cost increment while leaving its field values
inaccurate. The high-precision path also uses stable roots and scaled weights.

After solving in gap coordinates, the implementation reconstructs the gap
from the returned physical boundary and reevaluates both its cost excess and
its direct cost. The acceptance tolerance is
`8*eps*abs(K-Kmin)+2*max(ulp(K),ulp(Kmin))`. It returns the represented gap
and its actual residual. A boundary that cannot represent the requested cost
within that tolerance raises an error, even if the intermediate gap solve
had zero residual. This prevents reporting a different physical policy as an
exact inverse. There is no universal floating-point conditioning guarantee.

The bracketed solve uses the minimum legal relative tolerance, `4*eps`.
If its rounded physical boundary fails the unchanged acceptance rule, the
solver checks at most 16 neighboring representable boundaries on each side,
in increasing ULP distance. Every candidate must satisfy both original cost
checks. This resolves the ordinary default-parameter `K=0.01` rounding case
without accepting the unrepresentable `R=1e16,H=R+2,K=Kmin+1` case.

## Reproduction and observed results

Requirements: Python 3, NumPy, SciPy, and mpmath. Run from this repository:

```bash
python tools/hcsn/fixed_upper_cost_20261222/qualify.py \
  --output tools/hcsn/fixed_upper_cost_20261222/LOCAL_QUALIFICATION.json
```

The retained local receipt records nine passing test groups. It covers the
original formulas at 80 decimal digits, independent numerical boundary-value
solutions, physical-coordinate shape differences, cost and inverse
differences, endpoint rules, admissible cost ranges, and large-cost limits.
Feature-gradient checks include the moving normalization, the stopping
region, the contact point, the reset point, and the fixed upper wall.
The original formulas are independently evaluated without the implementation's
scaled coefficients or near-boundary series.

| Check | Observed maximum |
| --- | ---: |
| Scaled error against high-precision original fields | 2.99e-14 |
| Call error against independent ODE boundary-value solution | 6.80e-13 |
| Lower curvature error against that ODE solution | 7.57e-13 |
| Cost derivative discrepancy against finite differences, scaled | 1.98e-9 |
| Inverse derivative relative discrepancy against finite differences | 6.19e-11 |
| Inverse reset-gap error, scaled | 1.78e-16 |
| Large-cost inverse asymptote error, scaled | 9.09e-17 |
| Normalized Call cost derivative, away from contact | 4.21e-11 |
| Risk cost derivative, away from contact | 7.79e-11 |
| Three cancellation regression cases, relative error against independent oracle | 0 at binary64 output |
| Physical reset value at cost `1e20`, against large-cost limit | 2.22e-16 |
| Boundary at `K=0.01`, against an independent high-precision root | 4.16e-17 |
| Original high-precision matching-equation residual at `K=0.01` | 1.38e-17 |

At contact the features are C1 and piecewise C2. Their central finite
differences have first-order truncation bias: the observed maximum scaled
discrepancies are 7.50e-7 for normalized Call and 1.64e-6 for Risk at the
chosen step. The test halves that step and verifies that the discrepancy
decreases. These contact errors are reported rather than combined with the
interior second-order finite-difference checks.

The field comparisons use drift values `-5,-0.5,0,0.7,5`, reset gaps from
`1e-10` to `1000`, and a small-discount/short-delay case. Inverse checks include
gaps from `1e-12` to `1e6`, and costs up to `1e8`. Scale means division by
`1+abs(reference)`, except the documented gap scaling by `max(1,gap)` and
the inverse-derivative relative product. The receipt's elapsed time is
the duration of these scalar checks, not a neural-network training benchmark.

The additional regression cases came from independent adversarial review.
With `mu=5,r=1e-16,R=0,H=1`, cost increments at gaps `1e-20` and `1e-22`
are respectively `2.1465e-38` and `1.9890900000000002e-40`; with
`mu=0,R=0,H=1e-14`, the increment at gap `1e-16` is
`4.877057549928599e-18`. All match the independent high-precision original
formula. The unrepresentable example `R=1e16,H=R+2,K=Kmin+1` is rejected.
A full-field check in the small-discount model at `b=-0.2,x=0` gives
Call `0.042500000000000024` and slope `0.19999999999999696`, matching the
independent oracle; its previous binary64 cancellation cannot pass the suite.
A separate cost `1e20` check verifies both the physical reset value and its
spatial slope, preserving the nonzero distance from reset to the upper wall.
Finally, `mu=1e200,R=-1,H=0,b=-2` resolves `V(H)=-6.25e-202`, as separately
checked from the original formulas at 800 and 1000 decimal digits. This
regression prevents low-precision cancellation to zero from masquerading as
precision convergence.
The `K=0.01` follow-up also compares the returned boundary with an independent
80-digit root of the original value-matching equation, preserving the exact
predeclared positive-cost range used by the explanatory figure.

## Integration scope

The existing native network keeps the interval length `L` fixed. This module
keeps `H` fixed, so `L=H-b` changes along the inverse family. A future network
integration must differentiate the changing field normalization and grid
geometry, or choose a physical-coordinate discretization with its own
derivative. These functions must not be inserted into the current fixed-L
reverse pass while retaining its old derivatives.

Feature derivatives avoid squaring the potentially tiny Call normalization.
Risk source derivatives explicitly retain their zero endpoint values before
forming large sensitivity factors; unresolved nonfinite derivatives raise an
error rather than returning a NaN.

No existing fixed-L source, learned controller, archived benchmark, or Rust
crate is modified. The completed result is an executable stationary cost
parameterization; coupled-network training and HIA lowering remain separate
integration work.
