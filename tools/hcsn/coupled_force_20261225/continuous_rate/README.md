# Continuous reset flux from financial force fields

The continuous diffusion has an exact mean-first-passage quadrature and normalized stationary law. Its long-run event flux is `1 / E_a[tau_0]`. `PROOF_ZH.md` derives the formulas, correct absorbing/reset/reflecting boundary conditions, explicit local derivatives, and **strict concavity of log flux** in the three coefficients `(input, Call strength, Put strength)`. The strictness proof uses the different Call/Put boundary contact data.

This defines a smooth positive scalar neural operator with directly computable gradient and Hessian. A local rate-floor edit is a convex constraint on these three parameters. The rate remains a long-run event count per unit time; it is neither a finite-window probability nor the complete spike-timing distribution. The one-coordinate inverse is unique when the other two coefficients are fixed. Three distinct coefficient triples in `CHECKS.json` produce the same scalar rate, preserving the actual identifiability limitation.

## Numerical qualification

Sixteen predefined physical cases cover four reflecting tops and four parameter triples. Each compares 48/96/192-order positive double quadrature, an independent backward BVP, stationary density normalization, finite-difference derivatives, and five spatial meshes with both original and corrected reflection rules.

| Quantity | Largest measured discrepancy |
|---|---:|
| Financial NumPy value versus independent Green integral | `1.07e-14` |
| Financial NumPy value versus pinned Torch expression | `4.00e-15` |
| MFPT versus independent BVP, relative | `3.96e-11` |
| Stationary density normalization | `1.18e-13` |
| Explicit log-rate gradient versus finite differences | `4.99e-11` |
| Explicit log-rate Hessian versus five-point finite differences | `2.69e-9` |

For `I=.52, κ=.4, ρ=.7, σ=.4, a=.3, L=.8`, the continuum MFPT is `2.57445555635` and event flux is `0.388431642385`. At the fitted grid spacing `h=.1`, the original top self-loop raises the MFPT by **7.277%**; the isolated half-cell correction reduces the error to **0.4133%**. At `h=.00625`, these errors are **0.4302%** and **0.001668%** respectively.

The original reflection rule has an exact zero-drift diagnostic: its MFPT equals `a(2L+h-a)/(2D)`, corresponding to a reflecting top at `L+h/2`. The continuum top-`L` formula is `a(2L-a)/(2D)`. The isolated corrected rule doubles the top downward rate and removes this zero-drift offset exactly. It has not replaced the model used in the historical 48-fit panel. General-drift refinement is measured, not asserted to have a universal convergence order.

The finite top can substantially affect the model. The nominal rate drops from `0.38843` at `L=.8` to `0.28658` at `L=1.6`; weak restoring force `(I=.52, κ=.1, ρ=.3)` changes from `0.07166` to `0.003627` over the same interval. The full table retains larger tops as well. No infinite-domain conclusion is inferred from a convenient small top.

## Preserved failures and numerical limits

The first independent unscaled BVP exhausted its residual/node budget on a large-MFPT case. It was replaced by an equivalent solve scaled using only that BVP's own coarse solution. A second run found that a two-point Hessian finite difference at step `1e-4` had truncation error `4.245e-6`; a five-point formula reduced it to `8.62e-10` at the same step. The original acceptance gates and all physical points were retained. Both failed runs, source snapshots and step-size diagnostics remain in this directory; `REVISION_ZH.md` explains them.

The last full qualification completed in 13.484 seconds on CPU3. Adaptive error estimates and order-refinement differences are numerical diagnostics, not rigorous interval enclosures. `FinancialForces` explicitly restricts the numerical distance domain to `[0,4]`; the rate operator also checks its parameter, noise, reset, quadrature and float64 output domains.

## Reproduction

Restore the seven financial dependencies with the parent's `prepare_curve_sources.py`; do not rely on moving main, which deleted that legacy source directory. Then run in a fresh copied directory:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  taskset -c 3 python check.py --financial-root /tmp/hcsn-frozen-finance --out /tmp/continuous-checks.json
python figure.py
```

The figure uses committed qualification data plus explicitly labeled mathematical rate/density evaluations. `PLOT_DATA.json` contains every plotted value. The precomputed 192-order rule has 36,864 positive terms; its exact integral structure does not establish a runtime advantage over a conventional neural activation.
