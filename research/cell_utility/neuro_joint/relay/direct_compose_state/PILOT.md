# Invalid first replay and adapter correction

The first source-locked run is preserved in pilot.json. It excluded
12 airline targets after 16 unexpected AttributeError events. Inspection
of the verified source at the exception lines located 13 calls to
logger.warning in cancel_reservation and 3 to logger.info in
update_reservation_passengers. The logging shim implemented debug
only. This was an adapter bug. Most importantly the cancellation had
already mutated simulated state before the missing log method raised,
so state-bit agreement cannot detect this problem. Do not use the
pilot's task coverage, exception counts or rollback estimates.

Support all three no-output log methods. Inspect each direct logger
attribute used by the retained business handlers before any evaluation,
fail on a missing method, and add a regression test. Preserve the
initial plan, archived tasks, source pins, and all domain method bodies.
Re-run both orders after freezing this change. The four retail targets
with ValueError in the first run remain subject to the original
exclusion rule. No task has been replaced or manually corrected.
