# Exact binary whole-box q recheck protocol

This is one new bounded execution, separate from the original HCSN asynchronous trajectory and its cost ledger. It removes the historical decimal-display rounding assumption only. It continues to rely on the frozen analytic formulas and mpmath 1.3.0 outward interval operations.

Frozen source: hepta-private-ci@020b83f3208b06d1413e1da5642c6003ea6dd35f; the four graph/dependency hashes are embedded in check_binary_q.py and checked before and after the execution.

Execution: evaluate the normalized center once; evaluate the complete radius 1e-5 box once; call centered_bound once with the original exact-decimal preconditioner. Do not invoke verify.py, a radius search, independent finite-difference checks, an inverse solver, an optimizer or an asynchronous trajectory.

Each mpmath endpoint (sign, mantissa, exponent, bitcount) is interpreted as the exact rational (-1)^sign mantissa times 2^exponent. No float or display string enters any accepted bound. Full original binary endpoints and exact rational endpoints are retained for the center/box observations, derivatives, Hessians, margins, boundary, preconditioned Hessian and q.

Pass criteria: exactly two graph evaluations complete; all frozen source identities remain unchanged; all original center and box domain checks pass; every reported box-margin lower endpoint is positive; the exact rational upper endpoint for q is strictly less than 3/10. A human-readable decimal q is a diagnostic only.

Limits: one CPU by affinity; 512 MiB address space; 90/91 CPU seconds; 120 wall seconds; 8 MiB per file; one attempt, no automatic retry. The new child cost includes interpreter startup, imports, both evaluations, bound calculation, final output serialization and exit. The operator reports its own CPU separately and does not add nested timings to complete-child CPU.
