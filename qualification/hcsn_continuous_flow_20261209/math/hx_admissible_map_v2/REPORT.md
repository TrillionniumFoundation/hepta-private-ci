# HX margin-family map v2: finite materialization and reference-entry checks passed

The first frozen run passed **45 main points, one fully checked supplemental
pressure point, three predeclared pressure rejections, and 4,721 scalar gates**.
The new family provides P, alpha, b and R with their complete 4 by 3
Jacobian/JVP for C, zeta and z_alpha at fixed financial shape and epsilon.
The worst observed separately materialized N/b/R relative error was
**2.302500866e-11**, below the new 1e-8 gate. All **46 actual invocations** of
the unchanged float64 HX boundary entry also passed; its maximum b error was
**1.445670699e-12** and maximum R error was **8.673489605e-13**.

This resolves the declared finite materialization path **for a different
sufficient parameter family**. It does not preserve v1's financial parameters
at the same coordinates. The largest same-coordinate boundary ratio v2/v1 is
about **3.60 billion** in a case whose old numerator was extremely small.
The v1 7.91% discrepancy, its original sources/results, and the independent
237-ULP decomposition remain intact. This result must not be described as an
equivalent replacement for an existing trained network.

## Why the family changed

In v1, N=zeta+C*v could be a very small remainder in the financial formula
N=(P/m)J+C*n_C. The worst saved v1 case amplified a total P relative error of
only about 3.83e-14 into a 7.91% N/b/R error. Rounding the ideal P to its nearest
float64 accounted for only a small part of that discrepancy; fixed-moment and
parameter-generation error also mattered.

V2 fixes the following constants before testing:

\[
\chi=\frac{\sqrt{1+n_C^2}}{1024},\qquad \beta=\frac{1023}{1024}.
\]

It replaces zeta by zeta+C*chi in P and N and multiplies alpha by beta. Thus
N>C*chi and R<beta*M_h. The complete C derivative includes the C*chi path.
Using x=zeta/C and adding chi to both u and v preserves v-u=n_C, allowing the
stable alpha_x elimination and the full b/R chain to remain explicit.

The analytic numerator amplification is below 1025. If e_P and e_alpha denote
the complete relative parameter-generation errors against the ideal new
family, the independently reviewed bounds are

\[
d=1025e_P,\qquad
e_b\le\frac{d+e_\alpha}{1-e_\alpha},\qquad
e_R\le\frac{(1+e_\alpha)d+e_\alpha}{1-e_\alpha}.
\]

Positive slacks for d<1, e_alpha<1, beta*(1+e_alpha)<1 and
beta*(1+e_R)<1-e_P preserve the positive numerator and strict harmonic recovery
domain after materialization. The proof holds exact physical moments fixed;
it does not automatically cover an entry that recomputes approximate moments.
That is why an actual float64-entry check was added as a separate layer before
the first run.

## Three distinct checks

| Layer | What was executed | Maximum relative error | Gate |
|---|---|---:|---:|
| New composed coordinate map | Candidate versus independent 80-digit new-family values | 1.510205274e-12 | 5e-10 |
| Materialized parameters | Exact-binary P64/alpha64 in the 80-digit financial formula; N, b, R | 2.302500866e-11 | 1e-8 |
| Existing float64 reference entry | Actual `hx_exact_reference.boundary(Parameters(...))`; b | 1.445670699e-12 | 1e-8 |
| Existing float64 reference entry | R=alpha64*b64/m | 8.673489605e-13 | 1e-8 |

All 46 accepted points passed finite and strict-domain gates at every required
layer. The existing entry was actually invoked 46 times, all completed, and no
entry exception or domain failure occurred. It is the pinned float64 scalar
reference, not a separate native, GPU, float32 or neural-network implementation.

The 80-digit materialization errors were largest at the predeclared high-logit
pressure point. Its maximum N error was 2.302496801e-11, b error
2.302420681e-11, and R error 2.302500866e-11. All observed errors stayed below
their analytical propagation bounds without using the allowed 1e-60 numerical
comparison slack: the maximum excess was zero.

## Complete differentiated map

The original five-shape by nine-coordinate roster was retained. The supplemental
point uses the same old high-logit pressure coordinates, with its expected
acceptance declared before v2 execution because the new margins changed the
function. The other three original pressure coordinates remain explicit
underflow/overflow rejections, not successful float64 evaluations.

| Check across 46 accepted points | Components checked | Maximum error | Frozen gate |
|---|---:|---:|---:|
| Output values | 184 | 1.510205274e-12 relative | 5e-10 |
| Full 4 by 3 Jacobian | 552 | 1.510249993e-12 scaled | 2e-9 |
| Meaningful Jacobian entries | 391 | 4.032686747e-9 relative | 2e-7 |
| Two simultaneous JVPs | 368 | 5.034280428e-13 scaled | 2e-9 |
| Homogeneity identity | 184 | 3.952024199e-16 scaled | 5e-12 |
| Oracle 64/96-node agreement | 920 | 1.593086306e-58 scaled | 1e-35 |
| Oracle imaginary residue | 920 | 3.098602589e-79 scaled | 1e-35 |

Every Jacobian entry is retained, even where the relative-gradient gate is
inappropriate for a tiny signal. The candidate P_z_alpha is exactly zero at
all 46 accepted points. Candidate derivatives use explicit algebra, with no
autodiff or finite differences. The independent oracle imports neither the
candidate nor the old HX kernel and differentiates the complete new map with
complex Cauchy coefficients.

The high-logit pressure point has one equality in the recorded intermediate
float64 chain because sigmoid(100) rounds to one. This was anticipated by the
protocol. Its final alpha/recovery inequalities and its independent 80-digit
intermediate chain remain strict. This intermediate equality is retained in
the raw result and is not hidden as a purported strict float64 comparison.

## Finite margins and sensitivity

The maximum observed numerator amplification was **598.755300746**, below the
analytic limit 1025. The maximum e_P was 4.227109839e-13 and maximum e_alpha was
9.040295729e-13. The four minimum proof slacks were:

| Required positive quantity | Minimum observed |
|---|---:|
| 1 - 1025 e_P | 0.9999999995667212 |
| 1 - e_alpha | 0.9999999999990960 |
| 1 - beta (1 + e_alpha) | 0.0009765624990968533 |
| (1 - e_P) - beta (1 + e_R) | 0.0009765620659964044 |

The observed R/M_h maximum was 0.9986883005772865. The maximum alpha/beta was
0.9934309628491385. The observed n_C range still covers both signs,
[-0.7189542865, 0.5249681214]. Maximum dimensionless Jacobian row sums were
1 for P, 2.9996645416 for alpha, 2.2798246658 for b and 1.9999999976 for R.
These are forward sensitivity observations on finite points. They are not a
whole-domain numerical result, a lower bound on inverse conditioning, or proof
of identifiability or efficient learning.

## Quantified change from v1

`FAMILY_DISPLACEMENT_FROM_V1.json` compares the two saved 80-digit oracle
outputs at the identical 45 main input coordinates. This was postprocessing
of existing evidence, with no candidate/oracle/model execution or selection.

| Output | Minimum v2/v1 ratio | Maximum v2/v1 ratio | Location of maximum |
|---|---:|---:|---|
| P | 1.0000000000195313 | 2.315568287e9 | long_zero_tax_liquidity/cancellation_scale |
| alpha | 0.9593081809 | 2.296518207e9 | long_zero_tax_liquidity/cancellation_scale |
| b | 1.0000000000195411 | 3.597156508e9 | short_high_tax/cancellation_scale |
| R | 0.9990234375 | 3.450781666e9 | short_high_tax/cancellation_scale |

The largest changes occur where the old construction allowed extremely small
positive quantities. A fixed interior margin deliberately moves those points.
The new family may be useful as a parameterization for future training, but
existing coordinates/checkpoints cannot be presumed equivalent. No task quality,
training-time advantage, multimodal scaling result, or replacement of full-network
BP follows from these numerical qualifications. The seven historical financial
cases keep their previous classifications.

## Frozen evidence and costs

- Source manifest SHA256:
  `c198361bbb306057cbf88fc46344cc7dbe341cbca9d23f4b7a7413d697949437`.
- First result `result_v2.json` SHA256:
  `c291577f3351a1fb347ae79058287fa98979daed1e726af0344a74c1cff7cf21`.
- Pre-execution review SHA256:
  `1fd1911e3444cc8182f200adbf983426691cfc9efa6ce0c38da8c1cebb586555`.
- Saved family-comparison SHA256:
  `bbce18394aac98f8bc60e1455ed6e6b68cf5005f14990625306d2dcfa44f8623`.

The qualifier took 5.613770512 seconds; whole-process elapsed time including
startup was 6.436207192 seconds. Both are local Linux mathematical verification
costs, not training or inference speed measurements. The raw logs, source pins,
run start and receipt are retained. The wrapper verified before and after this
run that every original v1 source pin, its manifest and its result were unchanged.
No remote resource or model fitting was used, and there is no running job left
from this package.

## Independent post-execution evidence audit

`POST_EXECUTION_AUDIT.json` and `POST_EXECUTION_REVIEW.md` retain the independent
first-pass audit. It rechecked all 4,721 gates with standard-library Decimal
arithmetic on saved records, verified the ten v2 source pins and all original
v1 pins/result, and reviewed the 45+1+3 counts, 46 actual-entry records, strict
domains, four proof slacks and tighter error bounds. It did not import or
execute the candidate, oracle, existing HX function or a model.

The audit passed without an earlier failed audit attempt. Its internal elapsed
time was 0.123884809 seconds and enclosing process time was 0.179443460 seconds;
these are separate evidence-processing costs. The audit SHA256 is
`1afa03de61a8c49e969f4e88229c7c0f2b1bcca88f5b121f3228135e98f372a8`.
`SCIENTIFIC_SUMMARY_SANITIZED.json` contains the completed scientific summary,
including the original v1 discrepancy and the large output displacement.
