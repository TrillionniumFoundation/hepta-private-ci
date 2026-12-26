# Fixed read-only continuation

Publish all source members and the separate executor manifest before either role.
Use the exact source and executor manifest IDs in FINAL_HANDOFF. The source commit
is the actual immutable publication commit, never a placeholder.

1. Run execution/execute_once.py under /usr/bin/python3 -I -S with role logger,
   --commit ACTUAL_COMMIT --executor-manifest EXACT_EXECUTOR --output FRESH_LOGGER.
   No archive or model is read in this role.
2. Root directly verifies the first logger's authoritative outer exit0, complete
   original archive and successful preservation receipt. Inner RESULT alone never
   proves process success. The finalizer also requires manifest-bound PROCESS and
   ADMISSION with the exact successful source, role, environment and finalization
   controls described by PROTOCOL. Then run the same
   executor with role finalize, a fresh output, and --logger-root FRESH_LOGGER/science
   --logger-manifest SHA_OF_ITS_FILE_MANIFEST.
3. This second role reads only the immutable failed archive named in PLAN_FIXED.
   It does not rerun any old optimizer, model, head, reverse, kernel or qualification.
4. Preserve authoritative h terminal/stdout/stderr and the sibling original ZIP
   and RECEIPT. Original first training remains exit1 in every report.

Use a stable new h idempotency key for each of these two predetermined roles;
executable /usr/bin/python3, timeout150s, memory3221225472, nice15, CPUQuota100.
Set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS, MKL_NUM_THREADS and NUMEXPR_NUM_THREADS to1.
No automatic retry or widened gate. Local workspace and Library transport remain
unavailable; use the authorized ROG/project-Git original-preservation route.
