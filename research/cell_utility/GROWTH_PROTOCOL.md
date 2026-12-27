# Training coverage versus parallelism

An exploratory study after inspecting the original 55-task results. Use the
same weights rule and sealed evaluation tasks, now already exposed. Vary
training coverage only. Sort all training task keys in each domain by the
canonical SHA-256 of ["growth-v1", seed, task_root], for integer seeds 0–11.
For each nested prefix of 8, 16, 32, 64 (when smaller than full) and full
training task count, keep all successful demonstrations of both teachers.
The count includes attempted tasks even if neither teacher succeeded.
Keep empty tasks in the coverage denominator. Fit the pooled, manual and
automatically split estimators exactly as in discover.py, with its existing
three-fold training-only price 0.005. If fewer than three active groups
exist, fall back to the pooled head. Preserve the number of learned leaves.
Count ties as wrong. Require full-coverage numerical agreement with the first
replay. Record equal-task mean across orderings, range, adjacent decreases
and decreases in selected size. A repeated ordering contributes no new
evaluation tasks. This intervention varies coverage of simulated tasks,
not identities of users or concurrent processes.
