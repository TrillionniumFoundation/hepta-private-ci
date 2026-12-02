# Belief49 exact family exclusion and support diagnosis

The original single proposal returned numerical infeasibility without an endpoint. That original result remains **NUMERICAL_NO_ENDPOINT_UNPROVEN**. A separately frozen certificate study used one additional dual optimizer call and then proved an exact rational contradiction. A subsequent zero-optimizer support analysis removed the need for box compensation.

## Established conclusions

1. The original contracted action-map linear family and a relaxed mathematical outer family inside the declared coefficient box are empty. The exact certificate uses 50 nonnegative action multipliers and 49 exact residual-canceling box multipliers. Its exact outer RHS is strictly negative (upward binary64 bound −0.31920857507951844).
2. Deterministic exact elimination on those same 50 action rows yields 50 strictly positive rational multipliers, normalized sum 1, and exactly zero coefficients in all 49 dimensions. No box multiplier is required. The no-rounding ideal-sigmoid outer RHS is strictly negative (upward bound −0.31920857508389117). Thus enlarging the ±8 coefficient box cannot realize this complete specified action map in the fixed-hidden, fixed-Q ideal affine model.
3. These statements do not establish native libm/program impossibility, exclude every improving action map, or rule out body changes. No candidate, model forward, native forward, owner operation, or new world was produced.

## What the support says

| Row class | Support rows | Original target flips | Multiplier mass |
|---|---:|---:|---:|
| Terminal action 4 | 16 | 1 | 0.36947781762617643 |
| Terminal action 5 | 16 | 12 | 0.4185280591303274 |
| Continuation lower-side bound | 7 | 0 | 0.08147194086967252 |
| Continuation upper-side bound | 11 | 0 | 0.13052218237382374 |

The original box correction was only 2.0521850602413888e−14. Exact support refinement removes it entirely.

The 32 terminal support rows alone have full column rank and admit no normalized kernel on that support. This does not establish that all 46,107 terminal labels are linearly separable. Replacing terminal confidence thresholds by zero makes the existing box-completed witness RHS positive (+0.09308701831343211), so this particular witness no longer proves the relaxed system inconsistent. Presence of continuation rows alone does not prove that confidence constraints are the sole obstruction.

Under an explicitly conditional finite, no-overflow, round-to-nearest/gradual affine-fold model followed by mathematical sigmoid and mathematical score comparisons, the refined witness gives a necessary L1 norm of at least 2.8751752396025266e13. This is not a uniform theorem about the native exponential implementation.

## Cost and provenance

The original proposal used one numerical optimizer call. The separate certificate used one additional call: 932 simplex iterations, 3.723223385 solver CPU seconds, 3.728398138016928 solver wall seconds. Total certificate scope: 5.26979853 CPU seconds and 5.479372477973811 wall seconds. The exact support diagnosis added no optimizer call and used 1.130930391 CPU seconds and 4.670135699969251 wall seconds. Setup and validation costs are separately retained in private receipts. NDU remains Unpriced.

Executed source commits:
- Original action-map proposal: 4dd482b3f448677dcc3579cc5f5a62540037e83c.
- Separate exact certificate: fd2752f03770ccfe70a5eaaa9a1df161c87fc4c5.
- Exact support diagnosis: a9022e2101e4882774aecd5685f635f7790f5362.

All completed scopes passed their declared source/input/runtime drift checks. A first support launcher failed during import because one dependency was absent; it is preserved and was corrected in an explicit v2 before any support algebra ran. The older postprocessing job 1a237510fdb-e37d-744 still has UNKNOWN launch/cancel outcome. It was not replayed and no archive from it is claimed. Completed independent matrix and support evidence is separately pinned.

Private matrices, hidden representations, full proof multipliers, and runtime provenance remain on the research host. Public files expose only generic source and safe aggregate evidence.
