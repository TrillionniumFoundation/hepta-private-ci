# TRAIN span versus estimator error: complete target-informed diagnostic

The current 26-dimensional readout representation explains a material part of
HCSN's observed TRAIN error. This is a statement about **24 old observables plus
two held values**, not a statement that the complete HCSN probability state
contains no useful information. Each H population is read through refractory
mass and two inherited financial reward observables. The full state has 26 active
probability bins plus a physical refractory queue per population.

The old online experiment remains **0 / 24** at its frozen joint utility gate.
This diagnostic has no new future predictions, no candidate for adoption, and
does not turn a lower TRAIN projection error into a generalization result.

## Fixed mathematical question

For every original backend, seed and baseline/selected state definition, use
the original exposed TRAIN design and original output scale. No centering or
intercept is added. Let `X` be the 384 x 26 normalized design, `Y` the 384 x 4
normalized targets, and `W` the original fitted readout. With the declared SVD
cutoff `max(X.shape) * eps64 * largest_singular_value`, define

\[
P_XY=U_rU_r^\top Y,\quad r_\perp=Y-P_XY,\quad
r_\parallel=P_XY-XW.
\]

Then, for each output over the entire TRAIN design,

\[
\operatorname{MSE}(Y-XW)=
\operatorname{MSE}(r_\perp)+\operatorname{MSE}(r_\parallel)
+2\operatorname{mean}(r_\perp r_\parallel).
\]

The cross term is zero in exact arithmetic. The first term is the residual
outside this **finite sample, linear readout span**. The second is the error
inside the span left by the actual fitted readout, including its prior and mesh
constraints. The first is not an information theoretic lower bound for nonlinear
decoders or for the full latent state. Orthogonality is global; individual dt
views or subsets need not have zero cross term.

All 12 matrices have numerical rank 26 at this cutoff. The smallest singular
value is 334.70 to 6.62 billion times the cutoff across all rows. This is a
numerical rank result, not a proof of exact real arithmetic rank. No rank,
projection or channel was chosen from future performance.

## All backend, seed, stage and family results

Values use normalized output units. Each output has unit global TRAIN second
moment up to rounding; therefore the family MSE and family NMSE agree to that
rounding. The machine-readable result also retains every output in physical
units, the full spectrum, energy in each singular direction, and all original
source hashes.

| Model | Stage | Family | Actual MSE | Outside span | Within span | Cross term | Outside / actual |
|---|---|---|---:|---:|---:|---:|---:|
| 860201__hcsn | baseline | linear_filter | 0.00144198462 | 0.00065694541 | 0.00078503921 | -7.734e-19 | 45.5584% |
| 860201__hcsn | baseline | nonlinear_coupled_flow | 0.00818135993 | 0.0068478216 | 0.00133353833 | 5.396e-18 | 83.7003% |
| 860201__hcsn | selected | linear_filter | 0.00144064409 | 0.000657354851 | 0.000783289242 | -3e-18 | 45.6292% |
| 860201__hcsn | selected | nonlinear_coupled_flow | 0.0081785331 | 0.00684523922 | 0.00133329389 | -4.452e-18 | 83.6976% |
| 860201__tanh | baseline | linear_filter | 0.00244573377 | 0.00177353642 | 0.000672197344 | -2.759e-18 | 72.5155% |
| 860201__tanh | baseline | nonlinear_coupled_flow | 0.00702350278 | 0.00589007832 | 0.00113342446 | -8.849e-18 | 83.8624% |
| 860201__tanh | selected | linear_filter | 0.00244301881 | 0.00177675305 | 0.00066626576 | 3.298e-18 | 72.7278% |
| 860201__tanh | selected | nonlinear_coupled_flow | 0.0070142181 | 0.00590193681 | 0.00111228129 | 5.007e-18 | 84.1425% |
| 860201__ordinary_linear | baseline | linear_filter | 0.000156606755 | 6.9779993e-12 | 0.000156606748 | 6.047e-19 | 0.0000% |
| 860201__ordinary_linear | baseline | nonlinear_coupled_flow | 0.00816781883 | 0.00738046187 | 0.000787356961 | 5.278e-17 | 90.3603% |
| 860201__ordinary_linear | selected | linear_filter | 0.000109164901 | 7.17935433e-12 | 0.000109164894 | -1.176e-18 | 0.0000% |
| 860201__ordinary_linear | selected | nonlinear_coupled_flow | 0.00802746728 | 0.00738040109 | 0.00064706619 | -3.875e-17 | 91.9393% |
| 860203__hcsn | baseline | linear_filter | 0.000934163028 | 0.00074807924 | 0.000186083788 | -1.728e-18 | 80.0802% |
| 860203__hcsn | baseline | nonlinear_coupled_flow | 0.00734804083 | 0.00703218237 | 0.00031585846 | -2.897e-18 | 95.7015% |
| 860203__hcsn | selected | linear_filter | 0.000933148336 | 0.000747832363 | 0.000185315973 | 3.037e-18 | 80.1408% |
| 860203__hcsn | selected | nonlinear_coupled_flow | 0.00734745248 | 0.00703052336 | 0.000316929115 | -4.805e-18 | 95.6865% |
| 860203__tanh | baseline | linear_filter | 0.000986455191 | 0.000778867393 | 0.000207587798 | -9.816e-19 | 78.9562% |
| 860203__tanh | baseline | nonlinear_coupled_flow | 0.00634257817 | 0.00596883918 | 0.000373738985 | -2.107e-18 | 94.1075% |
| 860203__tanh | selected | linear_filter | 0.000966929798 | 0.000765304099 | 0.000201625699 | -1.366e-18 | 79.1478% |
| 860203__tanh | selected | nonlinear_coupled_flow | 0.00632388813 | 0.00594122124 | 0.000382666889 | -1.212e-18 | 93.9489% |
| 860203__ordinary_linear | baseline | linear_filter | 0.000272237363 | 9.48731801e-11 | 0.000272237268 | -8.012e-19 | 0.0000% |
| 860203__ordinary_linear | baseline | nonlinear_coupled_flow | 0.00858550467 | 0.00738360041 | 0.00120190426 | -2.829e-17 | 86.0008% |
| 860203__ordinary_linear | selected | linear_filter | 0.000230633265 | 9.84076788e-11 | 0.000230633167 | 1.071e-19 | 0.0000% |
| 860203__ordinary_linear | selected | nonlinear_coupled_flow | 0.00848341224 | 0.00738470355 | 0.00109870869 | 2.057e-17 | 87.0487% |

The largest identity residual is `1.0575488690785687e-17`; the largest absolute
per-output cross term is `8.3316419446459e-17`. The largest
`abs(U_r.T @ (Y - P_XY))` is `2.5259308533698288e-14`; all pass the predeclared
`2e-12` checks. These three quantities are distinct and are not combined into
one reported error maximum.

## What the result does and does not establish

For selected HCSN, outside-span error is 45.63% and 80.14% of the two seeds'
linear-family TRAIN error, and 83.70% and 95.69% of nonlinear TRAIN error. Thus
changing only the current readout fitting rule has a limited TRAIN improvement
ceiling, especially for the nonlinear family. The remaining within-span error
is real; the decomposition does not rule out useful improvements to its prior
or optimizer.

The selected ordinary reservoir almost exactly spans the linear TRAIN targets:
outside-span MSE is `7.179354332247812e-12` and `9.84076787774839e-11`.
Its current linear error is therefore almost entirely inside the represented
span. Conversely its nonlinear residual is `0.007380401094170911` and
`0.0073847035544339044`, slightly above HCSN's `0.00684523921549204` and
`0.0070305233647524595`. HCSN's much worse previously observed new-future
nonlinear error cannot be explained by a universally inferior TRAIN span.
The conditional representation and distribution shift must be distinguished.

Source inspection gives a concrete next discriminator. HCSN keeps 26 active
bins and a refractory queue per population, but the old recurrent/readout
interface exposes only three linear observables per population. The ordinary
control has 28 scalar states with physical time constants from 0.05 to 2 seconds.
An oracle on the old observables cannot decide whether missing predictive modes
remain in the complete H state or were never retained by its dynamics.
The next experiment will first compare nested old-observable and complete-state
TRAIN projections, then evaluate a separately frozen, dimension-controlled
readout on new future data. Projection fitting, additional reads, state sizes
and all readout parameters must be charged explicitly.

The 2026 ELL study concerns coordinated plasticity at multiple sites with
structured credit pathways. Its fast and slow learning rates are not state time
constants. It motivates a distinct later mechanism; it does not prove that
adding two readouts or more HCSN states produces its reported biological effect.
Primary source: Perks et al., Nature, 2026-09-02,
<https://doi.org/10.1038/s41586-026-10690-6>, published author manuscript
<https://pmc.ncbi.nlm.nih.gov/articles/PMC13784113/>. The 2025 preprint is a
different version: <https://pmc.ncbi.nlm.nih.gov/articles/PMC12236506/>.

## Execution, cost and evidence

Frozen source is commit `b0768a2` with script SHA
`367da216fac0fa0602d067079d4d661c8b83ccc0f1529041ec245937a6124107`.
Commit `1fc4069` first failed a local AST check because the printed summary
missed a closing brace; the fix preceded every remote computation. No remote
failure, SVD, oracle projection or encoder step occurred in that failed parse.

ROG job `1a254e94b6a-e37d-1b654` terminated succeeded, exit 0, with complete
durable output. It used the original pinned Python/NumPy environment and one
BLAS thread. Cloud priority remains recorded by the actual unresolved Colab
allocation and Kaggle access result; neither original job was resubmitted.
This small CPU diagnostic ran on the original numerical host.

| Cost | Actual |
|---|---:|
| New SVD decompositions | 12 |
| Target-informed TRAIN oracle projections | 12, four outputs each |
| Original readout matrix products | 12 |
| SVD wall time | 0.012315694970311597 s |
| Target projection plus original prediction time | 0.00043742608977481723 s |
| Inner script wall time | 0.10200854801223613 s |
| Outer child execution wall time | 0.1629445270227734 s |
| Process maximum RSS | 64,948 KiB |
| New encoder steps | 0 |
| Future or validation arrays decoded | 0 |
| Published predictive candidates | 0 |
| New future candidate evaluations | 0 |

The inner wall time is contained in the outer time; they must not be summed.
This **is supervised computation** because the TRAIN targets determine the
oracle projection. It is not a zero-fit or target-free diagnostic.

The full artifact is [evidence_oracle_v1/FULL_ARTIFACT.tar.gz](evidence_oracle_v1/FULL_ARTIFACT.tar.gz),
607,163 bytes, SHA256
`79cf3b7e502164898fc12f8480ec1cb071ce1ca5ae46bf55a09c23696411a1f7`.
All 9 source/result/log members were recovered and verified independently.
It contains all projected/actual TRAIN predictions, span residuals and
within-span errors (`DECOMPOSITION.npz`, 577,020 bytes), not just digests.
Archive construction took 0.019380782003281638 seconds and no model work.
Readable results are in [evidence_oracle_v1/RESULTS.json](evidence_oracle_v1/RESULTS.json).

The earlier full learning evidence is durably published at
`work/hepta-cell-dynamics-closure-20261208-v1`, exact GitHub readback
`0ed6157c94c32e4d72199d88d8020b4055dc8af2`. The bundle is 6,727,994 bytes,
SHA256 `a320754800181ade65a14bf716e3d1245631c762de30783e72908efc655f17b3`.
The publication receipt and exact ref are retained under [checkpoint_v1](checkpoint_v1).
No main-branch write or force push was performed. This later diagnostic is not
claimed to have been part of that earlier checkpoint.

HCSN utility remains **HOLD**; the original clock result remains
**5 observed + 1 UNKNOWN**; all old unresolved work remains unrecomputed.
The research capsules remain **UNANCHORED** and do not confer native Dataset,
ModelUpdate, CURRENT authority or adoption permission.
