# Strict support-output edit

This module closes one finite-dimensional gap: valid target probabilities do not ensure valid updated predictions. `StrictOutput` adds support-output nonnegativity and unit mass to protected robust linear editing. It checks feasibility before optimization and never assumes the zero update is feasible.

## Small CPU verification

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 tools/hcsn/strict_output_20261225/check.py
```

Dependencies are NumPy and SciPy; the repository dependency is unchanged `probability_write_20261225/polytope.py` at commit `829c8f4e7397e323ebed94058566d423aaaa2a6f`, SHA256 `dcb4e8b1f7df9e06b0b2af5c01364d33c33fc5b669c943ac7cfc50b42b3ef9b7`.

Main commit `583079ad13a8a8359771a5115ea927cf1f196b48` removed the old paired directory. Do not assume a main checkout contains these dependencies. `prepare_dependencies.py --git-repository /path/to/repo --out /fresh/replay` reconstructs an isolated bundle from exact 59031e4 preprocessing and 829c8f4 baseline Git objects, including the pinned probability kernel. Run `check.py` from its returned `module_root`; real comparisons also use the returned `baseline_root`. The Git objects must be available; no substitute from current main is accepted. See `MAIN_AUDIT_ZH.md` for the read-only migration and WSP/HIA review.

`cpu_checks.json` contains analytic, infeasibility, rank-deficient, independent primal-oracle and exhausted-budget checks. `analytic_fixture.json` is a complete synthetic edit source for integration testing, with no SHD or production-quality claim. `PROOF_ZH.md` defines the exact problem and numerical qualifications; `REAL_PROTOCOL_ZH.md` freezes the real-data comparison before execution.

The first unpolished L-BFGS-B check failed: random fixed-target examples stopped with negative probabilities as large as 2.54e-8. Fixed-step projected-gradient polishing now uses the remaining declared inner budget and the affine dual gradient. This development failure is retained rather than represented as an initially successful algorithm.

Default budget failure raises. `require_convergence=False` permits a diagnostic return only from an already verified feasible update and reports its actual gap, including negative worst values. FP64 checks are not interval-certified mathematical bounds. Singular-value truncation defines the declared numerical reachable subspace.

The `fallback` flag means a forced zero write. It remains false here; a nonconverged diagnostic can still return the verified phase-I feasible point with its own lower bound. That point is not presented as an optimum.

Only support outputs are constrained. Query data do not enter the editor; unseen-query probability validity, task accuracy improvement, full-model BP replacement and training-time advantage remain separate empirical questions.

For review, the solver/adapter and CPU proof checks form the first coherent change. The real-data runner and generated receipts form a separate stage; no baseline modules need modification.
