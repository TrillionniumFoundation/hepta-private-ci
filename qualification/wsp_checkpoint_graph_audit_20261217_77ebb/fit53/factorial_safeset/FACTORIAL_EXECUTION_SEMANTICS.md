# Execution limits and proof scope

The per-QP 120-second check runs at SLSQP callback/iteration boundaries and cannot preempt one internal C/Fortran iteration. The separate transport supervisor enforces the overall 900-second external wall limit and records elapsed time, exit status, output size and remaining disk. Solver limits and external supervision are reported separately; a solver timeout or ordinary numerical failure is not an infeasibility certificate.

The fixed-only bound `max(0,c-m)` is the exact union of the declared positive-margin witness cells for safe `{STOP,SUBMIT_0,SUBMIT_1}`. It is not the complete original argmax safety region at arbitrarily small positive margins. Other multiple-safe-action witness selection remains a deterministic local heuristic. Frozen binary64 coefficients are checked as exact rationals; final original Actor/action/value replay is the execution-semantic gate.

The radius 4 constraint applies to the 196-dimensional output head. The common W1 charges-column deletion has a separately recorded norm and is not included in a purported whole-model radius 4.
