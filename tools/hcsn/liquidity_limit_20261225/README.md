# Zero-liquidity native financial profile

The frozen R22 evaluator and boundary-inclusive 20261221 executable reject
liquidity below 0.002. This additive build accepts **[0, 0.04]**, preserving
the other physical limits, five financial outputs and ten tangent coordinates.
Zero liquidity enables a frictionless ablation and continuity checks at q=r.

## Contribution and provenance

The existing numerical kernels already remove the divided-difference
singularities by integration. This work qualifies that limit; it does not
introduce a new financial formula. Earlier zero-liquidity diagnostic cases
exist in ../unified_cell_r12_20261031/numerics/experiment.py and PROTOCOL.json,
where extended inputs were explicitly not admitted for training.

build.py checks the exact Git blob identities of four existing files, copies
them into a temporary build tree and replaces one physical lower-bound
declaration in that copy. BUILD_RECEIPT.json records the complete transformation.
Both the unchanged and extended executables use the same compiler. Historical
source files remain untouched; generated binaries are not committed.

## Interface

Input order: r delta alpha tax coupon principal sigma liquidity maturity x.

Output order: boundary b, equity E, first-hit probability F, discounted hit G,
bond value d. Each output has ten derivatives in input order.

| Coordinate | Lower | Upper |
| --- | ---: | ---: |
| r | 0.079 | 0.081 |
| delta | 0.0195 | 0.0205 |
| alpha | 0.59 | 0.61 |
| tax | 0.265 | 0.275 |
| coupon C | 6.30 | 6.48 |
| principal P | 61.0 | 62.4 |
| sigma | 0.15 | 0.4 |
| liquidity | 0 | 0.04 |
| maturity m | 0.5 | 2.0 |
| x = log(V/b) | 0 | 0.6 |

Existing admissibility and finite-output checks remain active. The parser
retains its 128-row and 1 MiB input limits.

The native derivatives hold x fixed. A caller using V as its state must also
differentiate x=log(V)-log(b):

\[
Y_\theta|_V=Y_\theta|_x-Y_x\,b_\theta/b.
\]

Equity has zero state slope at default; F and G generally do not. Dropping
this chain-rule term changes the risk gradients.

## Removable limit and independent check

Write q=r+liquidity, s=sigma sqrt(m), a=(r-delta-sigma^2/2)/sigma^2,
z=sqrt(a^2+2r/sigma^2), and zq=sqrt(a^2+2q/sigma^2). The original formula uses

\[
B(y)=\frac{\Phi(ys)-e^{(z^2-y^2)s^2/2}\Phi(-zs)}{z+y}.
\]

At zero liquidity zq=z, and

\[
B(-z)=s\phi(zs)-zs^2\Phi(-zs).
\]

An A7 divided difference N(y)/(z-y) similarly has limit -N'(z). The
100-digit oracle uses these analytic limits. The native code uses its
pre-existing integral formulas with all dual sensitivities; it does not
replace a neighborhood by a constant limit.

An independent frictionless accounting check uses gamma=a+z and aggregate
debt equal to the maturity integral of unit debt:

\[
E(V)=V+\frac{\pi C}{r}(1-e^{-\gamma x})
 -(1-\alpha)b e^{-\gamma x}
 -\int_0^m d(V,\tau;b)\,d\tau.
\]

This check does not evaluate A7.

## Observed validation

Execution: ai395, Linux x86_64/glibc 2.43, rustc 1.95.0, Python 3.14.4,
mpmath 1.3.0. The validator does not import NumPy or SciPy.

| Check | Result |
| --- | ---: |
| Value cases | 1,080 |
| Full ten-coordinate Jacobian cases | 59 |
| Oracle precision | 100 decimal digits |
| Maximum mixed value error | 2.3571966752796163e-14 |
| Maximum mixed Jacobian error | 6.225535668400541e-14 |
| Near-boundary equity relative error | 9.110140113073074e-16 |
| Near-boundary equity-gradient relative error | 3.128537002583763e-15 |
| Boundary risk/recovery identity error | 0 |
| Legacy overlap | 15 cases, identical values and Jacobians |
| Invalid-profile rejection | 21 cases |
| Independent frictionless identity | 3 cases, maximum mixed error 7.81472006172317e-15 |

Cases include all 256 corners of the eight unchanged physical coordinates
at zero liquidity and four state distances, plus baseline cases across
liquidity 0, 1e-15, 1e-12, 1e-9, 1e-6, 0.001 and 0.002 and state distances
down to 1e-12. All 13 checks passed in native execution and in saved-output
replay. They are sampled checks, not an exhaustive floating-point bound
over the full continuous parameter box.

At baseline zero liquidity, b=65.0484029360354 and
db/d(liquidity)=240.14337412878282. At x=0 the native equity and all its
first derivatives are exactly zero. The risk slopes remain
F_x=-4.140120748502603 and G_x=-4.413045878999136.

CANCELLATION.json separately compares literal f64 Eq12 with the qualified
kernel through the limit. The literal expression loses accuracy by
subtraction and is undefined at q=r. Frozen R22 already uses stable
integral kernels; its actual limitation addressed here is rejection of
liquidity below 0.002. The comparison does not attribute the literal
formula's instability to that frozen runtime.

## Reproduce from the repository root

~~~sh
python3 tools/hcsn/liquidity_limit_20261225/build.py \
  --rustc rustc \
  --output /tmp/hcsn-zero-liquidity \
  --frozen-output /tmp/hcsn-boundary-frozen \
  --receipt /tmp/hcsn-zero-liquidity-build.json

python3 tools/hcsn/liquidity_limit_20261225/validate.py \
  --binary /tmp/hcsn-zero-liquidity \
  --frozen-binary /tmp/hcsn-boundary-frozen \
  --build-receipt /tmp/hcsn-zero-liquidity-build.json \
  --output /tmp/hcsn-zero-liquidity-validation.json \
  --observations /tmp/hcsn-zero-liquidity-observations.json.gz

python3 tools/hcsn/liquidity_limit_20261225/cancellation_probe.py \
  --binary /tmp/hcsn-zero-liquidity \
  --frozen-binary /tmp/hcsn-boundary-frozen \
  --output /tmp/hcsn-zero-liquidity-cancellation.json
~~~

Saved native observations can be checked without a Rust compiler:

~~~sh
python3 tools/hcsn/liquidity_limit_20261225/validate.py \
  --replay tools/hcsn/liquidity_limit_20261225/OBSERVATIONS.json.gz \
  --output /tmp/hcsn-zero-liquidity-replay.json
~~~

Replay checks source identities, the exact transformation, validator
identity, input profiles, stored outputs and analytic references. It does
not run the executable again. The native and replay receipts state their
execution mode. Validation elapsed time is not an inference benchmark.

## HCSN scope

This extends the bounded static financial evaluator. Moving-boundary
transport, reset dynamics, neural task performance and HIA-native execution
remain separate. E, F and G retain their distinct meanings; risk does not
receive equity's smooth-pasting condition.

He and Xiong, Rollover Risk and Credit Risk, Journal of Finance 67(2),
391-430 (2012), DOI 10.1111/j.1540-6261.2012.01721.x,
https://www.princeton.edu/~wxiong/papers/rollover.pdf, Eq. (8), (12), (A7).
