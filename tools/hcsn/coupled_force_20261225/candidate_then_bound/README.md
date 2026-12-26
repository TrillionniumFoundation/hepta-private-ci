# Candidate first, global bound second

This is an isolated continuation of `../rate_floor_edit/`. It preserves that frozen module and reruns exactly its 20 designs with three methods: original scalar dual search, SLSQP candidate plus one-pass global qualification, and the independent SLSQP reference.

The candidate is an established SLSQP solve. A nonnegative stationary multiplier estimate and the existing strong-convexity residual correction provide a global lower bound. One outward interval pass supplies both feasible upper and residual-adjusted lower bounds. Solver success alone never qualifies an edit. See `METHOD_ZH.md` for the proof, exact active-face treatment, degenerate targets, and limitations.

## Results

All 60 fresh executions reached their intended outcomes: each method produced 16 ordinary qualified edits, two maximum-corner solutions, one already-feasible solution, and one infeasibility result. Maximum new-method global gap: **1.33654e-10**, below the frozen 1e-8 gate. All 57 returned parameter vectors passed the higher-order quadrature and independent BVP rate-floor checks.

The SLSQP reference's `qualified` status checks primal feasibility; the residual-dual methods additionally check a global objective gap. Agreement with the reference is supplemental evidence, not the global-bound proof.

For the 16 ordinary cases, CPU 3 with one numerical thread:

| Method | Median search seconds | Median interval seconds | Median total solver seconds | Median rate calls |
|---|---:|---:|---:|---:|
| Scalar dual | 0.072425 | 0.329961 | 0.398490 | 229 |
| Candidate plus global bound | 0.005078 | 0.160044 | 0.165536 | 15.5 |
| SLSQP reference | 0.005238 | 0.157312 | 0.163534 | 14.5 |

The paired new/dual solver time ratio has median **0.400782**, faster in 16/16 ordinary cases; including independent continuous-model verification gives **0.489464**. Across all 20 designs, the new method is faster than the scalar dual in 18/20. Both maximum-corner cases are retained as negative timings.

Do not infer a meaningful improvement over SLSQP: it is the same candidate algorithm; paired noise and cold-start work remain, and its median solver total is slightly lower. The reference's primal interval checker unnecessarily computes gradients. A separate preregistered 8-point × 3-repeat cost ablation compares against a minimal primal-only interval checker: complete global-bound work costs **1.334860×** the paired median wall time, **1.318655×** CPU time. The global guarantee is not free.

The formal panel took **20.929959 seconds**, including **0.204672 seconds** common operator setup. Per-problem setup, search, interval work, independent validation, full histories, failures, and outer harness remainder are retained in the raw results and summary. This is a local three-parameter rate-floor edit, not whole-network task training or a BP replacement claim.

## Evidence map

- `fast.py`: candidate, explicit point snapping, feasible repair, multiplier recovery, and interval acceptance.
- `check_fast.py`, `CHECKS.json`: real-work exception, call/wall caps, ordinary edit, near-corner and inaccessible targets.
- `PROTOCOL.json`, `experiment.py`, `RESULTS_CPU3.json`: immutable 20-case design reuse, new seeded method order, 60 fresh executions, all costs and validation.
- `COST_PROTOCOL.json`, `primal_interval.py`, `cost_check.py`, `COST_CHECKS.json`: qualification-only fairness ablation on frozen candidate points.
- `summarize.py`, `SUMMARY_CPU3.json`: source hashes and recomputable aggregation, with no optimization reruns.
- `METHOD_ZH.md`: mathematical and numerical contract, complete findings, remaining network-level scope.
- `MANIFEST.json`: frozen delivery hashes. Python bytecode caches are excluded.

## Reproduction

The evidence harness is explicitly Linux CPU-affinity based. It requires Python 3, NumPy, SciPy, and mpmath. Numerical versions and host details are in `RESULTS_CPU3.json`. The parent financial curves and continuous operator are the exact frozen sibling modules; the fixed financial-source restore is documented by `../DEPENDENCIES.json` and `../prepare_curve_sources.py`.

Read-only evidence aggregation from this directory:

```bash
python summarize.py
```

For a new execution, use a fresh copy of the complete `coupled_force_20261225/` tree. Archive this directory's existing check/panel/cost JSON and stdout/stderr artifacts in that copy, retaining the sibling `rate_floor_edit/RESULTS_CPU3.json` as the unchanged design source. Then run sequentially from this directory:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 taskset -c 3 python check_fast.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 taskset -c 3 python experiment.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 taskset -c 3 python cost_check.py
python summarize.py
```

The formal experiment and cost ablation refuse to overwrite their result files. A new run is new evidence and should keep its own manifest; it must not replace or silently revise this frozen delivery. The core solver can fail or return `unqualified` on cases outside this panel, and its budget checks cannot preempt a single in-flight numerical call.
