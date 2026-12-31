# Continuous zero-slope renewal tangent oracle

This module supplies a new continuous reference for the derivative with respect
to b at b=0 in the calendar drift `mu(t)=a+b*t/T`. It is separate from the
frozen 779-check fixed-grid qualification. It does not change or rerun that
qualification, its Torch graph, its discrete reference, or its results.

The numerical task is restricted to `x=1/2`, `sigma=3/4`, `T=2`, `r=1/4`,
and `a=0` or `a=-1/4`. Initial release is at calendar time zero, without an
initial refractory period. Each event is followed by the same deterministic
refractory period and a complete reset to distance x. There is no hidden
state surviving reset, other-cell feedback, moving boundary, fitting or new
training data. T is a fixed drift time scale, not a differentiated parameter.

## Mathematical source

The reviewed derivation is
`research/hcsn_free_boundary_flow_20261230/NONAUTONOMOUS_ZERO_SLOPE_TANGENT.zh.md`,
SHA256 `421d2f4217c4d0dda2ecea0568b1a5a3e86d85ab73872f0c4493da275e2010a3`.
It is a mathematical source, not an executable dependency.

For active duration u>0, define

\[
f_y(u)=\frac{y}{\sigma\sqrt{2\pi u^3}}
 e^{-(y+au)^2/(2\sigma^2u)},\quad
R_y(u)=\frac{y}{4T\sigma^2}e^{-ay/\sigma^2-a^2u/(2\sigma^2)}
 \operatorname{erfc}\left(\frac{y}{\sigma\sqrt{2u}}\right).
\]

At a release s, the first-passage density derivative is

\[
\partial_b f(s,s+u)|_0
=-\frac{(s+u/2)(x+au)}{T\sigma^2}f_x(u)-R_x(u).
\]

For event n, put y=nx, c=(n-1)r and u=t-c. Its density derivative is

\[
\partial_b j_n(t)|_0
=-\frac{t(y+au)}{2T\sigma^2}f_y(u)-R_y(u),\qquad u>0.
\]

The endpoint u=0 is the flat zero limit. There are eight active terms at
T=2; the ninth is at its zero endpoint. This finite count follows from the
refractory period; it is not a numerical truncation of an infinite series.

`oracle.evaluate(a)` computes JT_b by an eight-term sum. For M_b it
integrates each term over `0<v<T-c`, keeping the **varying calendar time
v+c** in the integrand. It does not freeze T inside that integral. F1_b
reuses the n=1 cumulative term, avoiding a duplicate quadrature. Result keys
M, JT and F1 contain derivatives, not base count/flux/probability values.

The separately written mpmath implementation uses the same reviewed
analytic formula at 80 decimal digits. It is an independent numerical
cross-check of arithmetic and quadrature, not a second mathematical proof
or an interval enclosure.

## Predeclared numerical controls

SciPy quad uses `epsabs=epsrel=1e-12`, `limit=256`, and internal breakpoints
at 1/4, 1/2 and 3/4 of every finite interval. Its reported absolute error
must be at most `5e-12`. mpmath uses 80 digits, tanh-sinh quadrature,
maximum degree 10, the same breakpoints and reported error gate `1e-45`.
These integrator error reports are diagnostics, not rigorous outward bounds.

Every readout and every event term is compared using
`abs(observed-reference)/max(1,abs(observed),abs(reference)) <= 2e-11`.
High-precision values are retained as decimal strings alongside binary64
display values. This new gate is not applied to the old grid's continuous
b-derivative error.

The unsimplified Volterra derivative is also evaluated at
`(s,u)=(0,1/8),(0,1),(1/2,1/2),(1,1)` in each family:

\[
g_b'(s,s+u)|_0+\int_0^u
\frac{\sqrt{u-v}}{2T\sigma\sqrt{2\pi}}
e^{-a^2(u-v)/(2\sigma^2)}f_x(v)\,dv.
\]

The source derivative includes `-u*p0/(2*T)`. Its cancellation with part
of the convolution is checked against the simplified formula; the kernel
derivative is not deleted when the b=0 kernel vanishes. Each point is
compared with both binary64 and mpmath closed formulas. These eight
controls add eight SciPy quadratures and no additional mpmath quadrature.

The protocol expects 151 checks: 6 initial identity/contract checks,
2 families with 25 checks each, 8 Volterra points with 8 checks each,
8 invalid inputs, 16 fixed counter checks, 2 callback reconciliations,
1 no-Torch-import check, and 4 final identity/uniqueness/count checks.
This describes the predeclared structure, not the outcome of an unrun task.

## Counts, costs and failures

The declared successful task would make 24 SciPy quadratures: 16 event
integrals and 8 Volterra controls. It would make 16 mpmath quadratures,
2 mpmath family evaluations and 8 mpmath point evaluations. Attempts and
completions are counted at actual entries. Callback counts are measured,
not predicted; SciPy callbacks are checked against native neval returns,
and global totals are reconciled with retained traces. No fictitious count
is assigned to native scalar exp/erfc or quadrature-internal operations.

Five invalid evaluate inputs and three invalid volterra_point inputs must
be rejected before quadrature, increasing only the corresponding public
entry's attempt counter. No Torch, backward, finite differences, optimizer,
checkpoint or training-data calls are made. The previous numerical result
is the only input artifact.

Quadrature, family, point and process costs are nested; do not add them as
independent costs. The process includes import/setup time and records CPU
time, peak RSS, actual library versions, active mpmath precision and thread
environment. Cloud scheduling, transport and research development costs
are outside that process timing. This is not a training-speed comparison.

All available failed traces, exceptions, warnings and counts are retained.
An unsuccessful gate gives a nonzero exit code. There are no retries,
sample replacements, changed thresholds, clipping or edits to old results.

## Existing-grid diagnostics and identities

The input path is fixed relative to the repository:
`research/hcsn_free_boundary_flow_20261230/cloud/colab_nonautonomous/nonautonomous.json.gz`.
Both compressed and decompressed identities are bound before evaluation:

- Gzip: 97,239 B,
  `20332ec6788cf51dcb1431ccf0bb7564196bc40349f0867b42d76b75e14c9de6`.
- Original JSON: 532,313 B,
  `1f49b68f2f1543244b6a9939780f22ec846f9b8f878483021d27612b36314519`.
- Original protocol identity embedded in that result:
  `977847498f96e370e224e1414a3b446e566fc3a0e5cb8d4badc09a88d1828e08`.

Only the saved b gradients for the two constant families at N=32/64/128/256
are compared with the new continuous numerical reference. Both the original
Torch and analytic discrete gradients remain unchanged. Absolute/scaled
errors and observed orders are reported without an acceptance threshold.
Nonmonotone errors and undefined orders remain visible. This does not give
a continuous oracle for arbitrary nonzero b, a uniform convergence theorem,
a rigorous floating-point enclosure, or an inverse method.

## Run after source review and protocol freeze

```bash
python -m tools.hcsn.zero_slope_oracle_20261230.qualify \
  --output research/hcsn_free_boundary_flow_20261230/ZERO_SLOPE_ORACLE_RESULTS.new.json
```

The output path must be new. PROTOCOL.json must be frozen and bind the
oracle.py, qualify.py and README.md hashes before a numerical run.

The required runtime bundle is these four files, including PROTOCOL.json,
plus the unchanged gzip at its declared repository-relative path. The proof
document can accompany the bundle but is not read by the program. The old
protocol file is not needed: its identity is checked inside the bound old
result. Scientific dependencies are NumPy, SciPy and mpmath; Torch is not
imported. Preserve the existing package directory hierarchy.
