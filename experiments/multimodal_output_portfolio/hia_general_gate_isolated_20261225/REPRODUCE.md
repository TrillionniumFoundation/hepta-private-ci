# Reproduction plan (not execution authorization)

1. Review and publish this complete candidate. Keep the original two upstream files intact.
   The unified patch is zero-context, for review; materialization uses the complete overlay bytes.
2. Choose an owned isolated Linux x86_64 CPython environment and a clean checkout of
   TrillionniumFoundation/Hepta@efc25976cddc127aca6ec763aea404a723adc7e1.
   Do not change a shared installation or unset its active HEPTA_* selectors.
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
