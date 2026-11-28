# Reject absent PFT identities before admission

The producer previously accepted an all-zero SHA-256 string as any of its five
contract pins. The unchanged StatisticsLedger accepted statistics and emitted
candidates containing each absent pin. The Chain native PFT loader rejects such
pins; changing its rejection would weaken the selected-candidate contract.

This change reserves the all-zero value in the producer's existing valid_digest
predicate. Contract validation now refuses it before creating a database.
Contribution source/sample identity validation refuses it before a transaction.
The binary packet codec imports the same predicate. Nonzero identities with
leading zeroes continue to work. No shape, numeric routine, aggregation order,
regularizer, schema, objective or authority predicate changed.

## Observed verification

The three added tests were run against the original producer first: the two
negative tests failed, and the state assertions showed actual database creation
and batch admission. The positive leading-zero test and all eight original
ledger tests passed. The preserved baseline suite returned 1 in 0.883492 seconds.

After the predicate change, the identical eleven-test suite passed in 0.906779
seconds. Its original controls exercise independent-process duplicate races,
competing heads, pre/post-commit crashes, restart, canonical accumulation order,
packet round trips, rank/type validation, overflow rejection and an independent
augmented least-squares comparison. Python AST parsing and git diff --check
also passed. The original Ruff binary and original scripts project configuration
then formatted the two changed Python files (both unchanged), followed by the
repository original just fmt command. The latter correctly reported no selected
language inputs because this base formatter excludes qualification paths. Exact
source bytes and ASTs stayed unchanged. Tests were not rerun after formatting.
Original and final stdout/stderr, formatter output and command receipts are
retained verbatim inside OBSERVATION.json.

These were isolated local producer tests. No native Chain binary or full Hepta
repository suite ran here. The Chain rejection was independently read from its
existing pin validator; it was not loosened. This closes an absent-identity
admission mismatch, not feature provenance, efficacy, FinalUse or consensus
credit. Already persisted all-zero research contracts are now refused on reopen;
they need a separately verified real identity, never an automatically substituted
placeholder.
