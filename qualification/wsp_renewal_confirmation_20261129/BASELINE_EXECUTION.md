# Whole-parent execution of the frozen Q147 baseline

This source makes the baseline preparation executable, but no private model or
new world has been run by this PR. It keeps the five-arm design in #7406 intact.

The supervisor authenticates the complete previously executed V2/V3 result files.
It freezes all five CPU allowances BEFORE the first new gradient call:
1.75, 2.25, 1.75, 2.25, 2.25 seconds for fits 11, 23, 37, 53, 71.
These come from the predeclared ceil-to-quarter-second rule on the maximum entire
parent cost, including failed attempts, planning and both candidate validations.
They do not assert equal measured cost or identical update counts.

Each parent runs once in an owned new process with one CPU and BLAS thread,
2 GiB address-space limit, 120-second wall limit, and a whole-process hard CPU
limit of ceil(B)+1 seconds. The phase clock starts before authenticating/loading
the original parent/GEN inputs and constructing the original soft-value Forest.
The gradient wrapper receives a callback that RAISES on the original exact
radius failure; a false return value cannot be accidentally ignored.

After the fixed training slice, the child serializes the actual candidate and
rereads its F64 head, protects B49 and all other model fields, and evaluates both
parent and candidate on all 32 original GEN worlds once. The original mean/tail
gate and final represented radius are checked within the same full B allowance.
A completed child can therefore return KEEP even after useful optimization.
No fresh-world data or additional hard-policy candidate search is involved.

Timeouts and failures preserve their owned artifacts and cost records. An OS kill
before a complete result leaves partial operation counts explicitly UNKNOWN
within the fixed caps, with actual process CPU and return status retained.
It is never a zero-cost result. Both model files and process logs stay private.

The bounded public CI adds existing-attempt immutability and budget-seal tampering
controls to the already passed original-objective tests. A real baseline attempt
still requires the fixed original inputs and final independent source review.
Cohort sealing, history exclusion and new-world confirmation remain separate
subsequent phases; this command cannot draw entropy or generate worlds.
