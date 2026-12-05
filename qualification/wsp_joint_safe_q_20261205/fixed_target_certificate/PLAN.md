# Single post-result exact certificate diagnostic

Scope: the unchanged joint-safe compiler result 7cb8670f033ec0556abfd9d20bbf69b50d616fc61d5a3afe9dcac8fa8ac2be4c,
execution plan d0e3c7d3f377a02d074e35483019cee4c2d37d389c12ea3aa919254ddef7f537,
and target seal ae37ee49d17d9e6cfa94fe06ce1440276d3d12adce0ecb4d0ce153ab6cb230f7.
The infeasible compiler run and all its files remain unchanged.

Run exactly one normalized nonnegative dual LP described in THEOREM.md, with
HiGHS dual simplex, presolve, one thread, 90-second solver limit, primal and
dual feasibility tolerances 1e-9. Its objective is a certificate proposal,
not parameter fitting; no model candidate is constructed. If the solve is
unsuccessful or the final exact K is nonpositive, retain INCONCLUSIVE and do
not retry, change targets, or lower the margin.

Use the frozen numerical matrix only to propose a sparse witness. Rebuild
each nonzero support row independently, without importing the compiler or
safe_algebra: validate its native feature message, original trained bytes,
hidden and observed score words, comparison semantics, original delta and
epsilon, and exact correspondence to the frozen numerical matrix/internal
RHS. Validate preservation against the frozen joint-safe mask; validate
improvement against the unchanged selected root. All source and input pins
are rechecked before and after execution. The exact box residual proof
includes the retained L1 auxiliary inequalities; exact dual feasibility or
optimality is not assumed.

Produce a standalone portable support witness and a standard-library
verifier. Keep full floating solver output and full execution metadata.
Report scientific solver calls separately: the earlier compiler made one;
this independent proof diagnostic is permitted one additional dual solve.

Execution: existing ROG CPU route after the documented Colab/Kaggle unknown
ledgers; no new provider request. One CPU, 2 GiB address-space/cgroup limit,
CPU soft 180 seconds and hard 200 seconds including cleanup, wall alarm
240 seconds, external timeout 270 seconds. Initial free disk at least
128 MiB. New evidence cap 32 MiB, including 8 MiB reserved for final result.
Zero model calls, zero entropy, zero dataset generation, zero fresh64 or
blind256 access. No existing checkpoint, controller or store is modified.
