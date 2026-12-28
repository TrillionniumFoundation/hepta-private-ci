# Retained joint-owner qualification: run 01

## Observed result

All **19 tests passed** from committed source
`43d53cc6679603a6d08314360980558e0fe9e9df`. There were no failures, errors or
skips. The test runner took 25.492 seconds; the enclosing qualification recorded
25.565390279 seconds of wall time, 6.128698054 seconds of parent CPU time and
3.72 seconds of child CPU time. The environment used Python 3.12.16 and NumPy
2.3.5 with one OpenBLAS and OpenMP thread. These are the actual execution times;
the suite is a finite transaction and recovery experiment.

The runner verified all 51 original source files at
`b98332e42a15986c576b7adbdaf6bd53a10c4d65`, pinned all eight local package inputs
and the imported HIA state adapter to the qualification commit, and verified
that their bytes remained unchanged. Exact hashes, runtime information and
scope flags are retained in [SUMMARY.json](evidence/run_01/SUMMARY.json).
The complete test log is [TESTS.log](evidence/run_01/TESTS.log).

## What the suite establishes within its declared trust boundary

The implementation uses the original `CellOwner`, population policy, model
loaders, inference methods and SQLite journal. It adds cohort metadata and a
transactional adoption API to that owner. The seven-cell dependency snapshot
contains the actual frozen identities of every member; the paired transition
changes MEM and PRED in one original owner transaction. The qualified examples
exercise original numeric models rather than a second ledger that only asserts
version equality.

| Area | Retained observation |
| --- | --- |
| Cohort qualification | The joint proposal binds the predecessor, all target members, dependencies and optional state-transition contract. Changed arguments under an accepted operation ID are refused. |
| Atomic model cutover | Invalid second-member adoption restores all original owner tables. Exiting after the first member or just before commit leaves the complete predecessor. |
| Concurrent adoption | Two distinct processes contend for the same predecessor. Exactly one commits; the other receives a stale-predecessor refusal. |
| ACK loss | Exiting after commit leaves a readable, exact acknowledgment. Replay returns that acknowledgment without another transition. |
| Multi-run consistency | Registering another run cannot bypass the logical cell's group membership. An unresolved operation in a non-anchor run blocks cutover. |
| Rollback | Joint rollback creates a new monotone group epoch and preserves consumed observations. Returning to an earlier identity does not restore its old adoption budget. |
| Successor use | A new process loads the accepted MEM/PRED artifacts and executes four actual original component operations under the accepted snapshot. |
| Partial consumption | A process exit after its first committed step leaves resumable work. Resume uses the exact committed original receipt rather than invoking that step again. |
| Unknown result | An unresolved original intent remains pending. Resume and abort refuse to erase the uncertainty; the exact host readback is reconciled before continuation. |
| Consumer isolation | Ordinary calls cannot interleave while a group consumer is pending. An abort racing the next reservation is checked inside the original step transaction. A new consumer cannot acquire over an older unresolved ordinary operation. |
| Auxiliary state finalization | A finalizer failure rolls back auxiliary state and the consumer ACK together. Previously committed component steps remain journaled and can be resumed. |
| Model/state continuity | Actual HIA eligibility is explicitly reset in the same model cutover transaction. A hook failure restores both model and HIA rows. A stale trace digest or changed hook binding refuses the whole cutover. Exact ACK replay does not call the reset hook again. |
| Bounded recovery | Sixty-four valid MEM operations can retain large original outputs while an aggregate consumer ACK exceeds its bound. An explicit abort succeeds using bounded references to the retained original receipts. |

There are six actual `os._exit` fault interruptions in seven individually
recorded worker launches, plus the two simultaneous CAS contenders. Four native
HIA calls create the nonzero eligibility states used by the cutover tests. The
HIA artifact is the previously retained, hash-verified Linux x86-64 executable;
these calls are artifact reexecution, not a compiler rebuild or native owner
qualification. The process records and native-call counts are indexed in
[VERIFICATION.json](evidence/run_01/VERIFICATION.json).

## Bounded-abort defect and additive correction

After initial implementation/test publication at
`443c0e4076e71eb8962f3947997b90bc2d8f25af` and
`70844f06c91b2f6e370c6f0269e6e70fb74e18a0`, review identified a real recovery gap:
the original abort acknowledgment copied every completed output. A consumer
could exceed the aggregate acknowledgment bound and then also exceed the abort
bound, despite all individual operations having known outcomes.

The additive correction was published as
`877ab232e39f4afe8a355ad0d911f6b79160dd03`. Abort schema
`hepta.joint-consumer-abort.v2` retains each original partition/request identity,
receipt digest, component identity and status. Full outputs remain in the
original intent journal. Existing version-1 acknowledgments are returned
unchanged. The correction does not change a learning experiment or its analysis
protocol.

In the retained case, 64 actual MEM calls, each with 128 inputs, produced
**397,596 bytes** of original serialized receipts. The new abort acknowledgment
occupies **19,521 bytes** in canonical JSON. An independent read of the retained
SQLite database verified that all 64 references exactly match their original
receipts, identities and statuses. The complete originals and the abort record
are present under
`cases/test_known_large_outputs_can_be_aborted_without_duplicating_payloads/case/`
inside the archive. This correction makes oversized known work recoverably
abortable; it does not remove the aggregate successful-consumer receipt limit.

## Complete evidence and integrity

[raw_cases.tar.gz](evidence/run_01/raw_cases.tar.gz) contains all 268 raw case
files, totaling 6,220,936 uncompressed bytes. Its SHA-256 is
`931e5505f5fb1651126ae108558468f41362d5d50cc80f5c6914b9f2943a3bb1`, and its
compressed size is 701,040 bytes. The archive preserves the actual SQLite files,
original model artifacts, worker exit records, exact readbacks and verification
records. The 19 tests produced 20 fixture instances because the pre-commit exit
test has two distinct interruption boundaries.

[MANIFEST.json](evidence/run_01/MANIFEST.json) is copied byte-for-byte from the
qualification output. It hashes the 268 case files and the original summary and
test log. Before and after packaging, every recorded size and hash was verified.
Every archive member was then compared against that manifest. All 40 retained
SQLite databases passed `PRAGMA integrity_check` through read-only immutable
connections; their bytes remained unchanged. No WAL or shared-memory sidecar was
present in the completed output.

[PACKAGE_MANIFEST.json](evidence/run_01/PACKAGE_MANIFEST.json) binds the archive,
copied evidence and verification report. Archive entry order, ownership, modes,
timestamps and gzip timestamp are fixed for reproducible packaging; the file
payloads themselves are the original execution bytes. Some refusal cases
deliberately retain unresolved intents. That is evidence of refusal semantics,
not a claim that every negative-test database is ready for new work.

## Limits and connection to the integrated experiment

This suite establishes bounded same-host behavior for the trusted Python owner
extension. Qualifier, component, finalizer and transition callbacks remain
trusted. A contract digest binds the declared contract and does not authenticate
arbitrary Python closure contents. All writers must use this owner contract;
Python cannot prevent a separately opened base owner or direct SQL writer from
ignoring it. Native witnessed recovery, independent evaluator credentials,
external action effects and production activation remain separate work.

The fixture uses already retained MEM/PRED parent and candidate checkpoints,
records 24 fresh observations of the old input values, and evaluates the
previously inspected six-cue panel. It is intentionally a transaction and
inference fixture. It supplies no new training-quality evidence, no new holdout,
no generalization result and no RSI result. The separate system-integration
driver must connect reconstructed committed producer data, the independently
frozen complementarity condition, joint acceptance, successor inference and HIA
state continuity. This package exposes and qualifies that connection without
substituting its older mechanical fixture for the integrated experiment.

Reproduction uses the committed runner and the exact pinned original source as
described in [README.md](README.md). A new run must use a new output directory.
The retained qualification is tied to the source commit above; publication of
these result files is an evidence-only descendant and does not change those
qualified inputs.
