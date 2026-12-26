# Persistent Call/Put force neuron

This module makes the previously verified financial Call/abandonment-option values participate in the membrane drift at every spatial state. It retains the membrane distribution across observation windows and supports repeated first-passage/reset events within a window. `PROOF_ZH.md` states the model, source-position marked-count construction, conditional convexity and precise finite-grid scope.

## Frozen 48-fit result

All 48 declared fits are present. The original interrupted 32 rows were preserved exactly in `original_snapshot/`; `resume.py` ran only the missing 16 with the unchanged original solver and verified data/source hashes. Runs used CPU3, one BLAS/Torch thread, two initializations, four seeds and a common cap of 96 full filters, 40 outer iterations and 15 seconds. Timing spans two execution sessions; each method's actual wall and process times are retained.

| Training samples | Method | Mean test NLL | Median training seconds |
|---:|---|---:|---:|
| 64 | Analytic L-BFGS-B | 0.4555727563 | 0.7964 |
| 64 | Torch L-BFGS-B | 0.4555727563 | 2.1260 |
| 64 | Source-count EM/GEM | 0.4543140764 | 4.0147 |
| 256 | Analytic L-BFGS-B | 0.4481195186 | 3.0205 |
| 256 | Torch L-BFGS-B | 0.4481195186 | 3.3562 |
| 256 | Source-count EM/GEM | 0.4481717690 | 15.1189 |

The analytic and actual Torch automatic derivatives produce final training objectives within `1.42e-14`; the largest paired test-NLL difference is `1.26e-10`. The analytic method was faster in 15/16 paired designs, with median Torch/analytic wall ratio 1.507 and process-time ratio 1.532. This is a small fixed-dimensional CPU result.

All 16 EM runs stopped at a declared budget: nine full-filter caps and seven wall caps. The longest in-flight native evaluation finished at 15.450 seconds. EM had a larger penalized training objective in all 16 pairs and a median wall-time ratio of 4.805 relative to analytic L-BFGS-B. Its test NLL was lower in 10/16 pairs, demonstrating that better training optimization and held-out prediction are different claims. No result was dropped because it disfavored a method.

`SUMMARY_CPU3.json` contains all paired differences, condition-specific metrics and statuses. `passed` in the full panel means completion without an execution exception; it does not relabel budget stops as convergence. Conditional convexity does not make the observed-data optimization globally convex or make the five coefficients uniquely identified from arbitrary endpoint data.

## Verification and cost accounting

`CHECKS.json` contains four independent dense matrix-exponential/Fréchet comparisons, 12 conditional Hessian checks, 80 monotone EM updates, and the zero-force reduction to the original persistent model. The frozen financial curves were checked against independent Green integrals. Eight additional actual Torch parity points are in the panel.

The original runner counts completed full filters after return. It already counts **all** conditional evaluations, including the before/proposal/line-search terms. One wall-capped run has 14 conditional calls from an unfinished final update; these are retained in its total rather than lost. The original broad exception path could have discarded partial history if a native execution had failed; no such failure occurred in these 48 rows.

`audited_fit.py` fixes that future-run observability gap without modifying the historical experiment. It records attempts, completions, failures, wall and process times in `finally` blocks, preserves the best completed feasible state, and restores temporarily wrapped methods. `AUDITED_FIT_CHECKS.json` injects declared failures **after real filter/conditional calculations**, verifies retained costs and best state, and checks that two genuine EM updates count every conditional call. It is a runner audit, not an additional performance result.

## Reproduction

Use Python 3 with NumPy, SciPy and PyTorch in float64. The dependency hashes in `DEPENDENCIES.json` pin `persistent.py` and `em.py`; copies of those files must remain in the sibling persistent module.

```bash
python check_coupled.py
python fit.py --out /tmp/new-coupled-panel.json
python check_audited_fit.py
python summarize.py
```

Evidence-producing checks refuse to overwrite their original files, so reproduce them in a fresh copied module directory. The formal panel requires CPU3 affinity and records its original environment. Source-count and tangent evaluations have unequal costs; identical call budgets do not imply equal FLOPs.

The audited main snapshot `583079ad13a8a8359771a5115ea927cf1f196b48` deleted the old `paired_renewal_20261225` directory. Curve regeneration therefore restores the **fixed `829c8f4e7397e323ebed94058566d423aaaa2a6f` Git objects**, not a moving main branch:

```bash
python prepare_curve_sources.py --git-repository /path/to/checkout --out /tmp/hcsn-frozen-finance
python prepare_curves.py --source-root /tmp/hcsn-frozen-finance --out /tmp/hcsn-curves-replay.json
```

This restores seven verified files into a fresh external directory and does not change the checkout. The fitted model uses the committed curve table and does not need these legacy imports during ordinary filtering.

`continuous_rate/` develops the separate continuous diffusion mean-first-passage/steady-state flux problem and the relationship to the mesh approximation. These rate results do not turn the frozen financial pricing formulas into closed-form finite-time transition probabilities for the new neural drift.
