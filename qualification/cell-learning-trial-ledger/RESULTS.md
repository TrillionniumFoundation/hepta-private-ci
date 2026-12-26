# Learning-trial ledger qualification

The frozen implementation passed **13 of 13 formal tests** at commit
`0afcec2be103fcf55aa8029c87439566c8f6e2e7`. There were no failures, errors or
skips, and the runner verified every package/direct-adapter source against that
commit before and after execution. This closes the bounded accounting and
recovery cases below inside the existing trusted Python owner. It does not
establish a production resource limiter or recursive self-improvement.

## Retained execution

| Measurement | Observed value |
| --- | ---: |
| Formal tests | 13 passed |
| Test runner wall time | 13.137 seconds |
| Complete measured run wall time | 13.198975760 seconds |
| Parent process CPU time | 3.459879261 seconds |
| Child process CPU time | 2.14 seconds |
| SQLite databases independently checked | 26 |
| Retained trials / history rows | 15 / 40 |
| Terminal / intentionally unresolved trials | 13 / 2 |
| Actual native primitive calls | 12 |
| Deliberate child-process exits | 5, across 4 interruption boundaries |
| Separate reservation-race workers | 2 |
| Python / NumPy | 3.12.16 / 2.3.5 |

The finite suite runs on the qualified Linux x86-64 native artifact. Timings
include fixture setup and verification; they are not a throughput comparison,
energy measurement or FLOP estimate. Original fixture preparation precedes
ledger installation and is not claimed as trial-metered learning work.

The original semantic fixture admits **128 training steps**. Its real metered
SGD proposal reserves two 64-step host operations, declares 128 steps, executes
one operation and records a derived issued contribution of **64 steps**. The
unused second operation is released. A two-operation reservation declaring only
64 steps is rejected before dispatch. A declaration above the actual 128-step
cap is also rejected. These checks use the fixture's actual cap rather than
assuming the global semantic ceiling or another producer's 1,024-step budget.

The width-5 and width-7 native calls in this package compute eligibility state;
their immutable parameter-training contributions are explicitly zero. Eleven
native calls have complete terminal invocation sequences. The twelfth executed
in a worker that exited before establishing a terminal outcome, and its entire
maximum reservation remains held. One actual original candidate-producing host
operation has its own complete sequence and 64-step contribution. Candidate
production leaves model/policy identity and original owner rows unchanged.

## What the finite cases establish

- A complete maximum resource vector is durable before primitive dispatch;
  failure in one coordinate rolls back every coordinate and the trial row.
- Source, profile, exact admission, actual semantic caps and immutable per-meter
  training contributions are checked together. Changing a component's budget
  without changing its upstream model identity is refused after installation.
- The issued/returned/raised sequence derives counts independently of the
  caller's reported totals. Missing terminal events or inconsistent counters
  cannot release a reservation. Calls that raise are still charged.
- Known failures retain their work identity and bounded row capacity. The same
  canonical work cannot be renamed to obtain another trial, including after a
  policy epoch changes. Unknown work also blocks altered configurations on the
  same logical Cell across different run partitions.
- A pending trial blocks policy migration. A mistaken auxiliary policy callback
  that resets charged work is detected by the extended protected-row digest;
  the entire policy transaction rolls back. A valid migration preserves total,
  held and charged allowances, while old exact receipts remain replayable.
- Real process exits cover a committed reservation before native dispatch,
  native return without a durable outcome, durable outcome before settlement,
  and committed settlement before acknowledgment. Explicit complete readback
  settles once; exact acknowledgment and receipt replay issue no new work.
- Two fresh processes race with different trial IDs for the same canonical
  work. One reserves, invokes and settles; the other is refused without a native
  call. One trial and one charge remain.

The two unresolved cases are deliberate failure fixtures. Exhausted or unknown
readback attempts preserve their held maximum; the suite does not relabel them
as successful execution to obtain a clean ledger.

## Independent audit and archive

The separate [verification report](evidence/run_01/INDEPENDENT_VERIFICATION.json)
reconstructs the ledger directly from SQLite and raw sequences without importing
the ledger implementation. It checks canonical request/admission identities,
all sequence pairs, per-meter conservation, per-Cell training contributions,
row bounds, terminal receipts and all database integrity results. The script
is retained as [verify_evidence.py](evidence/run_01/verify_evidence.py).

The archive preserves all **309 original formal-case files**, totaling
**4,785,641 bytes**, including original model artifacts, databases, incomplete
trials, negative readbacks, native outputs and process logs. The compressed
archive is **594,996 bytes** with SHA256:

`dd36ecbb4060f63880a16b82e81d2c53da4ccd0e3cfccad55b2edb4acfc0768f`

Independent SQLite readback subsequently created 13 empty WAL files and 13
32,768-byte shared-memory sidecars. The first packaging inventory equality
check therefore stopped, while every original file still matched the runner's
SHA and length. Those 26 ancillary files are retained under a separate
`post_verification_sidecars/` archive prefix and documented in
[PACKAGING_READBACK_NOTE.json](evidence/run_01/PACKAGING_READBACK_NOTE.json).
No test, training run, original database payload or source was changed or
rerun to resolve that packaging observation.

[SUMMARY.json](evidence/run_01/SUMMARY.json) and
[TESTS.log](evidence/run_01/TESTS.log) retain the original runner result.
[MANIFEST.json](evidence/run_01/MANIFEST.json) binds its original files;
[PACKAGE_MANIFEST.json](evidence/run_01/PACKAGE_MANIFEST.json) binds the exported
archive and supplementary audit artifacts. Extract the archive beside the
summary, then run the retained verifier against that directory to independently
recompute the accounting. A fresh formal execution must use the exact frozen
commit and the command described in the package README.

## Remaining scope boundaries

This adapter currently admits one to three original semantic components and a
fixed host-reviewed meter catalog. A temporal learner needs a separately bound
cost/admission adapter. Initial semantic caps come from the trusted host's
actual component because upstream identity omits `SemanticBudget`; historical
model hashes alone do not recover that admission. Meter implementations,
dimensions and training-step contributions must describe the actual fixed unit
of work. Uninstrumented Python, native loader/OS integrity, external providers,
independent evaluator credentials and full-system compute remain outside this
qualification. The model and policy evaluators retain their separate authority.
