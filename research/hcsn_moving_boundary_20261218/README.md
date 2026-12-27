# Differentiable moving-boundary risk for HCSN

This research backend connects deterministic moving-boundary first passage to
ordinary tensor backpropagation. It uses the entire boundary trajectory and
returns first-hit probability, survival and discounted first-hit mass. It does
not change the production clock, learning-rule schema or default model.

## Existing results and this increment

The repository already has the polygonal killed-kernel construction, monotone
spatial probability brackets, Brownian-bridge validation and likelihood-ratio
path gradients on the
[HX wire frontier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/MOVING_ZH.md).
The [four-state frontier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/MOVING_BOUNDARY_RISK_ZH.md)
also proves slope envelopes, pricing-error budgets and a joint-generator
residual identity. None of those results is claimed as new here.

The increment is reusable NumPy/SciPy and batched Torch implementations,
deterministic derivatives through every boundary knot and physical input,
discounted first-hit accumulation, and explicit truncation diagnostics. Tests
use analytic first-hit integrals, semigroup identities, coordinate translation,
all-input gradients and spatial refinement. `protocol.json` fixes the follow-on
numerical and synthetic learning experiments before their execution.

## Model and operator

Let `A(t) = A0 + mu*t + sigma*W(t)`, with `sigma > 0`. A **deterministic**
continuous polygon `b(t)` has fixed time knots. First passage stops at
`tau = inf{t >= 0: A(t) <= b(t)}`. On a segment of duration `h` and boundary
slope `v`, distance has drift `a = mu-v`. For positive endpoints,

\[
k_a(h;x,y)=\frac{\exp[-(y-x-ah)^2/(2\sigma^2h)]}{\sqrt{2\pi\sigma^2h}}
\left(1-\exp[-2xy/(\sigma^2h)]\right).
\]

The bracket is Brownian-bridge survival, including crossings between two
positive endpoints. It is evaluated with `-expm1(...)`. Successive kernels
propagate an unconditional surviving subdensity, without normalization.

For `q >= 0`, the local first-hit and discounted first-hit quantities are

\[
F_a(x,h)=\Phi\!\left(\frac{-x-ah}{\sigma\sqrt h}\right)
+e^{-2ax/\sigma^2}\Phi\!\left(\frac{-x+ah}{\sigma\sqrt h}\right),
\]
\[
G_{q,a}(x,h)=e^{(-a+c)x/\sigma^2}\Phi\!\left(\frac{-x-ch}{\sigma\sqrt h}\right)
+e^{(-a-c)x/\sigma^2}\Phi\!\left(\frac{-x+ch}{\sigma\sqrt h}\right),
\quad c=\sqrt{a^2+2q\sigma^2}.
\]

Numerics use scaled complementary error functions and rationalized roots to
avoid cancellation at tiny diffusion. Accumulating hits segment by segment
also avoids `1-survival` cancellation. Discounted increments include
`exp(-q*t_segment)`. These stopping-time quantities relate to the debt-pricing
decomposition in [He and Xiong, Journal of Finance 67(2), 2012](https://www.princeton.edu/~wxiong/papers/rollover.pdf).
They are different from an equity value or a smooth debt-loss channel.

## Error accounting

Positive Gauss--Legendre quadrature covers `[0,U]`. For the **exact truncated
integrals**, accumulated hit mass `H_U` and terminal survival `S_U` satisfy
`H_U <= F <= 1-S_U`. Their unallocated mass is nonnegative and at most

\[
\min\!\left(1,\sum_{i=1}^{n-1}
\overline\Phi\!\left(\frac{U-[A_0+\mu t_i-b_i]}{\sigma\sqrt{t_i}}\right)\right).
\]

Only internal knots are truncated; final-segment survival is analytic.
Ordinary floating-point quadrature has an additional error. Grid agreement
and a nearly closed mass balance are diagnostics, not rigorous error bounds.
The implementation rejects mass loss beyond the tail budget plus `1e-8`,
mass creation or inconsistent discounted mass. These guards reject the observed
unresolved narrow-Gaussian failures. They do not establish the accuracy of every
accepted result or exclude all other numerical errors. Low-resolution failures
remain in the results.

For a C2 path with independently justified interval bounds `|b''| <= M_i`,
the polygon plus/minus `max_i M_i*h_i^2/8` encloses the curve. Keep the absolute
initial state fixed when moving either envelope, including at time zero.
These probability comparisons are not gradient-error bounds.

## Differentiation and execution

For positive initial distance, positive segment lengths and nonzero diffusion,
the finite quadrature formula built from exact kernels is smooth in its knots,
`A0`, `mu` and `sigma`. The implementation uses guarded FP64 evaluation and
piecewise analytic approximations; autograd applies the tensor chain rule on
the evaluated branch. There is no global smoothness guarantee across
approximation switches, initial contact or rejection boundaries. Spatial
refinement must qualify the continuous-integral approximation, and changing
the time-knot count is outside this derivative contract.

```python
import torch
from torch_boundary import MovingBoundary

layer = MovingBoundary([0.0, 0.4, 1.0], nodes=256, discount=0.5)
boundary = torch.tensor([0.0, 0.03, -0.01], dtype=torch.float64, requires_grad=True)
hit, survival, discounted = layer(boundary, 0.2, 0.03, 0.25)
hit.backward()
```

Run from this directory with NumPy/SciPy and, for tensor checks, Torch:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -v test_moving_boundary.py test_torch_boundary.py
```

A future boundary must be predicted from information available at the forecast
origin. Using future observed messages leaks information. Conditioning on a
boundary driven by the same Brownian noise does not leave an independent
Brownian asset process. That feedback needs its joint law. This backend does
not solve the joint optimal-stopping problem, add recurrent reset, or establish
a multimodal encoder advantage.

## Research deliverables

The [Chinese synthesis](SYNTHESIS_ZH.md) connects the original financial model,
the repository audit, new mathematics, implementation and measured outcomes.
The [network and training design](HCSN_ARCHITECTURE_AND_TRAINING_ZH.md) specifies
causal messages, distribution state, identifiable edits and multimodal comparisons.
The following artifacts retain separate source identities and experimental scopes.

| Component | Description and evidence |
|---|---|
| Repository audit | [Pinned main inventory and research frontier review](audit/REPOSITORY_AUDIT_ZH.md) |
| Subsequent main changes | [Complete endpoint tree audit through 009f2025](audit/MAIN_DELTA_20261218_ZH.md) |
| Original He–Xiong model | [Equations, barrier, numerical reference and interpretation](audit/HX_MATHEMATICAL_REVIEW.md) |
| Population-density foundations | [Primary sources, continuous renewal correspondence and the specific research increment](PRIOR_ART_AND_POPULATION_DENSITY_ZH.md) |
| Passage and gradients | [69-case qualification](results/numeric_v2.json), including rejected coarse grids |
| Observed-label learning | [Three datasets and full results](results/learning_v1/summary.json), [independent audit](audit/learning_v1_review/LEARNING_FINAL_REVIEW.md) |
| Fixed-diffusion cache | [Paired timings and limitations](fixed_diffusion_validation/RESULTS_ZH.md), [full learning replay](results/fixed_learning_v1/summary.json) |
| Smooth risk channel | [TP2/C1 proof](MOVING_BOUNDARY_C1_CHANNEL_THEORY.md), [NumPy qualification](SMOOTH_RISK_QUALIFICATION_ZH.md), [full Torch VJP qualification](torch_smooth_validation/RESULTS_ZH.md), [independent review](audit/torch_smooth_review/REVIEW_ZH.md) |
| Correlated boundary | [Joint Gaussian reduction and independent simulation](JOINT_GAUSSIAN_ZH.md) |
| Repeated events | [Calendar-time renewal specification](REFRACTORY_RENEWAL_CLOSURE.md), [forward qualification retaining every refinement failure](renewal_validation/RESULTS_ZH.md), [first-order VJP and one Torch update](renewal_vjp/RESULTS_ZH.md) |
| Smooth feedback oscillations | [Two-state supercritical Hopf existence theorem, with explicit scope](TWO_STATE_HOPF_THEORY_ZH.md) |
| Encoder expressivity | [Positive-margin approximation and explicit conditioning limits](POSITIVE_MARGIN_APPROXIMATION_ZH.md) |
| Call and free boundary | [Cash-flow compatibility, verified quadratic continuation value and noncomplementary two-channel example](CALL_VALUE_AND_FREE_BOUNDARY_COMPATIBILITY_ZH.md); mathematical construction only |
| Boundary-slope changes | [Cusp correction theory](renewal_cusp/THEORY_ZH.md), [retained first-run failures](renewal_cusp/RESULTS_ZH.md), [six-grid refinement qualification](renewal_cusp/REFINEMENT_V2_ZH.md) |
| Corrected renewal gradients | [Full beta-chain VJP, 104 coordinate comparisons and one update](renewal_cusp_vjp/RESULTS_ZH.md), [independent static review](audit/renewal_cusp_vjp_review/REVIEW_ZH.md) |
| Aggregate renewal | [Exact finite-grid transport and adjoint](aggregate_renewal/THEORY_ZH.md), [forward/domain/budget qualification](aggregate_renewal/FORWARD_RESULTS_ZH.md), [full-gradient qualification and saved arrays](aggregate_renewal/VJP_RESULTS_ZH.md), [paired CPU protocol](aggregate_renewal/PAIRED_PERFORMANCE_PROTOCOL_ZH.md), [paired results](aggregate_renewal/PAIRED_PERFORMANCE_RESULTS_ZH.md) and [raw complete results](aggregate_renewal/results/paired_performance_v1/summary.json) |
| Sparse macro cusp | [Exact restricted-family theory](aggregate_renewal/SPARSE_CUSP_THEORY_ZH.md), [implementation contract](sparse_cusp_renewal/README.md), [20-stage forward qualification](sparse_cusp_renewal/FORWARD_RESULTS_ZH.md), [108-comparison full VJP qualification](sparse_cusp_renewal/VJP_RESULTS_ZH.md); no measured speed claim |
| Cusp numerical domain | [Positivity implication and local summation bounds](sparse_cusp_renewal/POSITIVITY_AND_CONDITIONING_ZH.md), [smooth feasible boundary coordinates](sparse_cusp_renewal/FEASIBLE_BOUNDARY_PARAMETERIZATION_ZH.md), [post-hoc saved-record diagnostics](sparse_cusp_renewal/CONDITIONING_POSTHOC_ZH.md) |
| Exponential cusp memory | [Positive-integral representation and conditional error bounds](aggregate_renewal/CUSP_EXPONENTIAL_MEMORY_THEORY_ZH.md), [independent derivation and gradient bounds](audit/aggregate_renewal_review/EXPONENTIAL_MEMORY_REVIEW_ZH.md); theory only |
| Direct calibration | [Scalar inverse problem, fresh 272-attempt run and failure analysis](calibration/RESULTS_ZH.md) |
| Protected C1 edits | [Nine frozen-feature margin edits, independent references and rejected cases](c1_margin_edit/RESULTS_ZH.md), [independent review](audit/c1_margin_edit_review/REVIEW_ZH.md) |
| Local physical identification | [Perpetual F/G inverse and 14-case qualification](dual_channel_identification/RESULTS_ZH.md), [23-case two-discount qualification](two_discount_identification/RESULTS_ZH.md), [same-path close-discount statistical limit](two_discount_identification/SAME_PATH_LIMIT_ZH.md), [renewal rate/variability inverse theory](RENEWAL_RATE_VARIABILITY_INVERSE_ZH.md) |
| Native adoption | [Explicit research profile](INTEGRATION_PROFILE.json), [HIA numerical contract](HIA_NUMERICAL_CONTRACT_ZH.md) |
| Compute resources | [Initial provider snapshot](audit/compute_readiness.json), [inconclusive later recheck](audit/COMPUTE_RECHECK_20261218.md), [SSH and provider state separated in the latest entry refresh](audit/COMPUTE_REFRESH_V2_ZH.md) |
| Executor recovery | [Preserved source identities and remote publication](audit/EXECUTOR_RECOVERY_CUSP_20261218.json), [bounded pocket4 dependency checks](audit/pocket4_fallback_dependency_check_20261218.json) |

### Reproduction

Experiments require NumPy, SciPy, Torch and mpmath; plots additionally require
Matplotlib. Exact versions and source hashes are recorded in each result.
Use a fresh output directory for every run. The archived corrected-renewal
qualifier does not itself refuse existing output paths; use its
[fresh-directory launcher](renewal_cusp_vjp/RUN_FRESH_README.md), which reserves
a new directory before starting the child. The recorded first run used an
equivalent exclusive-directory outer guard. From this directory, for example:

```bash
python fixed_diffusion_validation/benchmark.py --output fixed_diffusion_validation/new_run
python replay_fixed_learning.py --output results/new_learning_replay
python qualify_smooth_risk.py --output results/new_smooth_risk.json
python calibration/run_risk_calibration.py --source-commit b8edcbf57159150d02e4c635d2f3d9c4b4bf7268 --output calibration/results/new_run
python -B plot_qualification.py --output-dir /tmp/new_hcsn_figures
python -B plot_renewal_qualification.py --output-dir /tmp/new_hcsn_figures
```

The plotting script reads retained results and performs no new experiment.
For controlled timing, serialize competing local workloads and retain host
load information; a shared host is not an exclusive benchmark machine.

During this research an executor reset removed unpublished calibration raw
records. [The recovery record](calibration/ENVIRONMENT_RESET_20261218.md)
distinguishes surviving historical aggregate observations from the fully retained
fresh run. No historical per-attempt measurements were reconstructed from means.
