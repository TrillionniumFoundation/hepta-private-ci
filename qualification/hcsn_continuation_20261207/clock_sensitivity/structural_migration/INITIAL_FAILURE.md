# First execution retained

Source `c46dabdf820e58bc9fe9f94deb07412f2b5be080`, ROG durable job
`1a251bbcc44-e37d-19351`, owned directory `structural_migration_v1`.
The program exited 1 after 0.113933899 seconds at module import:
`ImportError: cannot import name 'variant' from 'faults'`.
Importing the frozen codec added the old cold-state directory to `sys.path`;
the generic `faults` name selected its older module. Execution stopped before
calling `run`, before capsule loading, state migration, or numerical continuation.
There were no fits or state steps. The original SOURCE, stdout, stderr and
EXECUTION record remain unmodified on ROG and are included in the archive.

Repair: use the unambiguous name `migration_faults` for this experiment. Preserve
all math, parameters, states, inputs, clock, thresholds, and cases. Retry uses
a newly sealed source and a new owned `structural_migration_v1_retry` directory;
the initial failure is not overwritten or reclassified as success.
