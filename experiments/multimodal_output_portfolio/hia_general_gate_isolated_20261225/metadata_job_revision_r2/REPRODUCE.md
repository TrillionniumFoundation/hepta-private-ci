# Reproduction plan (not execution authorization)

1. Review and publish this complete candidate. Keep the original two upstream files intact.
   The unified patch is zero-context, for review; materialization uses the complete overlay bytes.
2. Choose an owned isolated Linux x86_64 CPython environment and a clean checkout of
   TrillionniumFoundation/Hepta@efc25976cddc127aca6ec763aea404a723adc7e1.
   Do not change a shared installation or unset any HEPTA_* variable.
   The normal runtime supplies HEPTA_RUNTIME_JOB_ID. Preserve it; all other HEPTA_* names refuse.
   A metadata capture and a later qualification have different job IDs; each keeps its own
   before/after binding. The qualification child inherits exactly its outer job's ID.
3. Separately authorize metadata-only capture:
   EXACT_PYTHON -I -B capture_environment.py --source-manifest PUBLISHED_SOURCE_SHA
     --git EXACT_GIT --linker EXACT_GNU_LD --output FRESH_ENVIRONMENT_DIRECTORY
   This is a literal argv template: replace identity fields only after observing them.
   There is no install, solver check, compiler or native gate call in this preparation.
4. Read back the lock, actual preparation status and streams; publish its original bytes/SHA.
   Missing or mismatched Z3 is a blocker, not permission to replace a runtime or silently install.
5. After a separate first-qualification authorization, use one stable host request key:
   LOCKED_PYTHON -I -B execute_once.py --commit ACTUAL_CANDIDATE_COMMIT
     --source-manifest PUBLISHED_SOURCE_SHA --environment-lock PUBLISHED_LOCK_PATH
     --environment-sha256 PUBLISHED_LOCK_SHA --base-checkout OWNED_EXACT_BASE_CHECKOUT
     --output ONE_FRESH_QUALIFICATION_DIRECTORY
   The caller selects nice15, 1 CPU, 5GiB and 420s; the program applies the tighter child limits.
   It does not request cloud/GPU resources, authenticate, modify services or adopt an artifact.
6. Preserve actual host process state/stdout/stderr, full directory, full ZIP and receipt.
   The outer return code, inner terminal, full archive, all expected counts and proofs must pass.
   A first failure stays a failure. A transport-unknown job is observed under its original key only.
   No retry, fallback profile, changed matrix, higher timeout, or alternate output directory.

The source package intentionally contains no fabricated environment lock, result or executable.
Environment data and source commit are late-bound only through a separately reviewed immutable lock
and actual publication receipt. The matrix, algorithms and resource limits are already fixed.

## Metadata revision r2

The original first metadata attempt under c2bf1203038394d70afa1b2cdbef83114a62dc55 exited 1.
Keep that attempt, the original packet e91802606920df1aee5c9b16aeff4f0367765db2 and its manifest.
Do not reuse its output directory or call it an environment lock. Review and publish this new source first.

The separately authorized mapping-only command and host limits are fixed in
MAPPING_QUALIFICATION_PLAN.json. It reads synthetic mappings only; no actual environment values,
Z3/Hepta imports, solver/native/model calls or child processes. Its 16-case plan is not a passed result.
Normal runtime status and complete originals must be checked before any next stage is authorized.

A missing pinned source checkout or Python/Z3 binding remains an explicit blocker.
Read-only discovery is not permission to install dependencies, clear selectors, switch a live owner,
allocate cloud resources or modify a shared runtime. New metadata capture still needs an actual
observed executable path and separate root authorization; it is not launched by either fixture or runner.
