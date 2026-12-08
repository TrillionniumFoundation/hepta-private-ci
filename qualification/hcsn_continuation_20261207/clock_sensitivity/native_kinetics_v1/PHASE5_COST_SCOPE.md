# Owner cost instrumentation correction

SOURCE ONLY. No module imported, state advanced, fit, finite-difference probe or future read.

This phase charges the initial static-array hash, every public step-input finite check,
and each read-return finite check before performing the operation. Rejected attempts
keep these counts. `finite_positions` and `array_hash_bytes` describe the explicit
owner-level instrumentation, including `records`/`validate`; they are not a census of
internal NumPy, clock, legacy-engine or kernel checks. `copied_bytes` counts only the
explicitly tracked copies, while `export_bytes` separately records snapshot copies.
They do not count all NumPy allocations. The enclosing wall/CPU timers include the
whole attempted operation, including internal checks and failed work. Nested times
are not summed as disjoint costs. No old cost receipt is rewritten.
