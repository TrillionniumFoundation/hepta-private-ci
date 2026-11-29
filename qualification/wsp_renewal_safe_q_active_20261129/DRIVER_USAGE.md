# Frozen V3 GEN solver ablation

Creation status: no real V3 model run. The initial core mathematical CI passed at
e110af8a01cdc47926e52107a3e54dbc5a4a674f. Independent review then corrected
Fraction bit-cap coverage and strict-JSON failure evidence, completed at
ab8863b2ad88aa9304e15f11feb88cd813391545.
The corrected source and this adapter need CI and final independent review
before one real five-parent run.

The runtime requires the same Python/NumPy environment as the completed V2.
Set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS, MKL_NUM_THREADS and
NUMEXPR_NUM_THREADS to 1 before Python starts. Use a new private output directory,
one CPU, at least 1 GiB (prefer 2 GiB), and the original 120 CPU seconds per parent.

```sh
python -B run_active_safe_q.py \
  --inputs PRIVATE_ORIGINAL_INPUTS \
  --pinned PRIVATE_ORIGINAL_LOADERS \
  --original-protocol PRIVATE_ORIGINAL_PROTOCOL \
  --v2-result PRIVATE_COMPLETE_V2_RESULT \
  --output NEW_PRIVATE_OUTPUT
```

The original five loader files and the sibling V1, V2, and exact-checker modules
must match every seal. The protocol authenticates the completed V2 RESULT and,
for each parent, the target, protected path, and original matrix/RHS bytes.
Only the numerical projection solver changes. No warm start, new target,
row relaxation, extra sample, model gradient, or retry is allowed.

Each parent keeps its own result or failure with attempted work. A solver
abstention is an UNKNOWN computation result, not evidence that the permitted
parameter ball cannot repair the model. The original hard-policy and exact
Fraction certificates decide qualification; raw KKT convergence alone does not.
All costs include the retained original unprotected control and validation.

The later independent confirmation design must include this arm regardless
of these GEN results and must predeclare KEEP for failed/unqualified parents.
Do not reuse these GEN worlds as fresh evidence or publish raw arrays/models.
