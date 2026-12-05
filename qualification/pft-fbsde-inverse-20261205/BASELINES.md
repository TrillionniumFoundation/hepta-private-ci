# Endpoint identification and fixed-feature baselines

Research scope: synthetic finite-dimensional inverse problems, not an LLM training result.

Run with NumPy and SciPy:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python endpoint_inverse.py --seeds 20 --output endpoint_results.json
```

The experiment constructs distinct linear maps with identical observed endpoints,
then checks held-out behavior. It also tests a fixed 30-dimensional analytic
first-passage feature map under heterogeneous client partitions, a same-dimension
tanh and Fourier comparison, exact old-support retention constraints, and a
gradient baseline for the same quadratic objective.

Recorded local results across 20 data seeds:

| Diagnostic | Result |
|---|---:|
| Largest endpoint MSE among equivalent fitting weights | 2.50e-29 |
| Held-out MSE, minimum-norm / nullspace scale 1 / scale 3 | 0.6212 / 1.2506 / 6.2161 |
| Central vs summed-statistics maximum prediction difference | 4.69e-13 |
| Central analytic-feature MSE | 0.01440 |
| Average-local-weights MSE | 0.18154 |
| Same-dimension tanh MSE | 0.01108 |
| Same-dimension Fourier MSE | 0.02900 |

The tanh comparison is better on the main mixed-distribution test in all 20
data seeds. The experiment does not establish a special predictive advantage
for analytic Hepta-like features. Feature constructors are fixed across these
seeds; the seeds vary sampled data, not every possible architecture design.

The distributed identity requires an identical frozen feature map, objective,
row weighting, and parameter coordinates. It is not an identity for independently
learned representations or a proof of privacy. Small floating-point differences
between platforms are expected; elapsed times are not portable speed claims.

The retention example deliberately has compatible new tasks and an explicit old
support subspace. Preserving finite anchors alone fails to preserve a broader old
domain. No claims of general retention or autonomous adoption follow.

Reference baseline: Fani et al., *Accelerating Heterogeneous Federated Learning
with Closed-form Classifiers*, ICML 2024,
https://proceedings.mlr.press/v235/fani-24a.html.

Raw JSON records include every seed, construction and solve times, numerical
library versions, source SHA-256, and the scope limitations.
