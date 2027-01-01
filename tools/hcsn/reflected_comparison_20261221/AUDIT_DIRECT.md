# Saved Direct algebra audit

Prepared before the first matched-comparison execution. This file reports no
experimental result. `audit_direct_algebra.py` reads an actual extracted
execution directory and the frozen scientific protocol:

```bash
python audit_direct_algebra.py --execution /path/to/execution --protocol /path/to/EXECUTION_PROTOCOL.json --output /path/to/new_algebra_audit
```

The output directory must be new and outside the execution directory. The
script hashes every input it reads, rechecks the hashes after calculation,
and writes `REPORT.json`, `CHECKS.jsonl.gz` and `RECEIPT.json`. It never invokes
the native binary, imports a neural implementation, changes a checkpoint,
evaluates a population law or opens the development dataset. Syntax checking
the source is distinct from running this audit on data.

## Recomputed quantities

The preflight component checks all 64 recorded plus/minus CE differences and
scaled errors, binds them to the 128 saved perturbed predictions, and checks
the effective-coordinate conversion of the saved raw gradient. It also checks
the frozen-head affine logits and CE for the one baseline and all 128 perturbed
feature rows. It does not generate a new perturbation or body derivative.

For each Direct round, the audit recomputes the frozen-head logits, output CE
error and independent NumPy solution of the eight-dimensional head system.
It verifies the full-vector cap, reconstructs every saved delta-q from the
target/template formulas, and uses all saved q rows to compute the global
minimum slack ratio and its first minimizing row. It verifies beta, alpha,
adjusted targets and the saved residual-corrected CE diagnostics.

Every saved collocation design/drive row is read. For each cell, NumPy matrix
products independently reaccumulate Gram, rhs and y-square. Column RMS scales,
the current coefficient anchor and the regularized normal equations are
reconstructed. All four constrained active sets are independently solved;
saved coefficients, stationarity, bound gradients, objectives and the selected
solution are checked. The resulting uncapped coefficient direction is bound
to the driver's saved direction. These are new saved-statistics linear solves,
not new candidate-model tests.

The separate `audit_comparison_records.py` covers complete candidate search,
checkpoint installation/frozen134, overall saved predictions and endpoint
comparisons. This algebra audit does not replace that record audit.

## Numerical and accounting scope

Default scalar/vector consistency tolerance is
`2e-11 + 2e-10 * abs(reference)`, with tighter tolerances for cap, alpha, CE and
saved central-difference arithmetic. Native KKT legality uses the protocol's
`1e-8*(1+max(abs(normal-equation rhs)))`. The independent solve is performed on
moments reaccumulated from the saved binary64 rows; this is not an enclosure
of ideal real-valued trajectories. NumPy's different summation and solve
ordering is intentionally independent of the native Cholesky implementation.

The report counts actual `numpy.linalg.solve` calls and attempted/completed
right-hand sides, eigensolver calls, affine-head rows, softmax rows, CE rows,
moment-reaccumulation rows, and saved-CE difference operations. It does not
claim a known internal LAPACK factorization count. A fully successful 24-round
audit with 32 complete targets and four complete cells per round has 408 NumPy
solve calls covering 1,152 RHS, 96 eigensolver calls, 1,665 CE rows and 64 saved
central-difference arithmetic checks. Early failures retain their actual
prefix counts rather than these expected totals.

Timing begins before NumPy import and ends through report writing; Python
process startup before that timestamp and the final receipt write are outside
the named interval. The root can retain external process timing separately.
All costs belong to a new offline audit and must not be reported as zero
regression work or included twice in native training time.

Raw q/design evidence closes the saved-data minimum-bound and moment audit
gaps. It still does not independently establish the original boundary trace,
phase fields or probability population which generated those observations.
The reported replay q/speed/lower-state summaries are checked for consistency
with available algebra, not by rerunning the population dynamics. No quality,
generalization or training-speed conclusion follows from an algebra pass.
