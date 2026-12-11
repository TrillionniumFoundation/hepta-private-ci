# Operational readiness clarification before any paired fit

Version 1 has not executed. A completed cloud qualification was retained, but
its release command returned FIXED_RUNTIME_NOT_FOUND. The authorized provider
inventory subsequently showed no runtimes, zero assignments and zero hourly
consumption for the original account. Requiring the vanished runtime to return
a successful release receipt would not measure a remaining active workload.

Version 2 accepts either an actual release receipt or provider-confirmed absence
as evidence of cloud inactivity. It changes only the readiness schema and guard,
and clarifies that shared-host compute isolation concerns the measured ROG CPU.
It preserves the original failed release record and does not modify its journal.
No solver, objective, data, start, gate, schedule, repeat count, warmup or timing
scope changes. All source versions remain available. This change is made before
any paired warmup or real repeated fit, with no paired results available.
