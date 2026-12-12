# Sufficient-domain map v1: passed composed map, open materialization limitation

The frozen first execution passed all **45 main points, four predeclared
pressure rejections, and 3,735 scalar checks**. This is a float64 implementation
of the sufficient-domain coordinate map with the complete 4 by 3 Jacobian/JVP
for **C, zeta and z_alpha at fixed financial shape and epsilon**. It is not a
full physical-parameter Jacobian, a trained neuron, or a network benchmark.

The separate integration diagnostic found a material limitation: storing P
and alpha separately in float64 and passing them back into the original
financial-parameter formula produced a **7.9105529901%** relative discrepancy
in N, b and R at `short_high_tax/cancellation_scale`. All 45 such reconstituted
points still satisfied the strict sufficient domain, but their value accuracy
does not follow from the composed-map result. This version is preserved as
executed, including this discrepancy. A subsequent family with a positive
numerator margin must be versioned separately; it would change the mathematical
parameter family rather than repair these identical v1 points losslessly.

## What was checked

Five fixed financial shapes were crossed with nine fixed coordinate rows.
The financial shapes include short/long maturity, zero tax/liquidity, high tax,
and low/high diffusion. The coordinates cover C and zeta from 1e-8 through
1e8, logits from -20 through 20, and smoothing epsilon 1e-3 or 1e-6. These are
45 finite points. No statement about every intervening float64 point or a
float32 implementation is implied.

The candidate reuses only the frozen finite-maturity HX moment kernel and
computes the coordinate derivatives analytically. The independent reference
uses 80-decimal Gaussian moments, a different A0 expression, the original
financial numerator, and 64/96-node complex Cauchy derivatives. It does not
import the candidate derivative or the existing HX kernel. The candidate
contains no finite-difference or autodiff derivative.

| Quantity | Maximum observed error | Frozen gate |
|---|---:|---:|
| Four output values, relative | 1.1768665334e-11 | 5e-10 |
| Twelve Jacobian entries, output-scaled | 5.8847549239e-12 | 2e-9 |
| Meaningful Jacobian entries, relative | 1.8446629950e-9 | 2e-7 |
| Two simultaneous JVPs, output-scaled | 1.9615840648e-12 | 2e-9 |
| Homogeneity identity, output-scaled | 3.4653574203e-16 | 5e-12 |
| Oracle 64/96-node consistency, scaled | 1.5930863080e-58 | 1e-35 |
| Oracle imaginary residue, scaled | 2.2494414243e-70 | 1e-35 |

All outputs, main final-domain inequalities, and main intermediate recovery
chains were independently checked. The structural P derivative with respect
to z_alpha is exactly zero in the candidate. All 12 entries, including tiny
derivatives, remain in the raw result; the relative-gradient gate applies only
above the predeclared 1e-7 scaled reference-signal threshold.

## Finite sensitivity and safety observations

The observed n_C range was [-0.7189542865, 0.5249681214], covering both signs.
The maximum row sums of the dimensionless reference sensitivities were 1 for P,
2.9996645416 for alpha, 2.3234270920 for b, and 1.9999999976 for R. These are
finite-point sensitivity observations, not a whole-domain conditioning proof.

R/M_h ranged from 5.8428248512e-13 to 0.99999999793634. M_h/min(p,g) reached
0.9999999999995853. The strict inequalities were representable on the main
roster, but these small safety gaps motivate an explicitly different family
with a numerical recovery margin. They do not establish that narrowing the
floating-point type would retain the domain.

The four pressure points exercised a rounded-to-one alpha, sigmoid underflow,
recovery underflow, and output overflow. Each received the predeclared explicit
numerical-admission rejection. The independent high-precision final domain
remained valid. These rejected points were not counted as successful numeric
evaluations, and none of the seven historical financial-case labels changed.

## Why separate materialization is a different contract

The composed map evaluates the small positive quantity N=zeta+C*v directly.
A financial entry that receives only P instead reconstructs N=(P/m)J+C*n_C.
When n_C is negative and the smoothing term is small, it subtracts large terms.
The independent integration diagnostic treats the returned P, alpha and C as
exact binary floats and reconstructs N, b and R with 80-digit physical moments.
It therefore includes all parameter-generation error relative to the ideal
map, including moment approximation and final rounding; the observed 7.91%
cannot be attributed to the last rounding operation alone.

This diagnostic was added before execution and was explicitly outside the
primary map gates. Passing those gates does not make the integration discrepancy
disappear. Carrying only a stable b into an old pricing entry also does not by
itself prove that every source term and smooth-fit relation has been composed
consistently. A complete integration needs a specified numerical contract.

## Evidence and execution identity

- Frozen source manifest: `SOURCE_MANIFEST.json`, SHA256
  `7d43acf3a161e3b12c0f24c8a1cf316054c196c57516faadec3788e93226dc51`.
- Raw first result: `result_v1.json`, SHA256
  `46bf811495e0b2cc0a5f3581f7d855492159752b104a044fe382787396a26502`.
- `PRE_EXECUTION_REVIEW.md` contains the independent algebra, oracle, source,
  admission and evidence-retention review completed before freeze.
- `RUN_START.json`, `RUN_RECEIPT.json` and the two raw log files retain the
  execution record. No frozen source, roster or gate was changed after results.

The local Linux qualification took 5.676591141 seconds inside the qualifier
and 6.615168783 seconds including process startup. These are qualification
costs, not inference or training speed measurements. No remote resource,
task data, fitting, model forward pass or gradient training was used.

## Independent saved-evidence audit

`POST_EXECUTION_AUDIT.json` and `POST_EXECUTION_REVIEW.md` retain the independent
review of all 3,735 gates, source identities and saved arrays. The reviewer did
not import or rerun the candidate, moment oracle or model. Decimal arithmetic
on the saved values separated the worst materialization error into two parts:
the candidate P is 237 float64 ULP below the correctly rounded high-precision
P, despite a total P relative error of only -3.82709e-14. Rounding the ideal
P to its nearest float64 alone contributes approximately +4.286556e-5 to the
relative N error; the remaining parameter-generation contribution is about
-0.07914839546. Their sum gives the observed -0.07910552990 discrepancy.

This is direct evidence of error amplification by the small positive
remainder. It supports a new family with a controlled numerator margin while
preserving the fact that v1 itself did not meet that separate integration
accuracy goal.
