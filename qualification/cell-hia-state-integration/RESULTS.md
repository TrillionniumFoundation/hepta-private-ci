# Native state persistence and replay: observed result

The first full execution of the three source files committed in
`cd4bf9e886b2ff5db7efd41614566ab415cda33f` passed. Their local Git blob identities
were compared with the committed GitHub files before launching the run.

This result re-executes the pinned, previously emitted HIA machine artifact.
It does not qualify a fresh compiler build. The recorded source, Core and machine
digests are preserved in each native receipt and the final report.

| Observation | Result |
| --- | --- |
| Qualification status | `PASS_NATIVE_STATE_PERSISTENCE_AND_REPLAY` |
| Native calls in this execution | 523 |
| Accepted native calls | 522 |
| Native numerical refusals | 1, with unchanged persisted state and frame |
| Calls performing radial L1 scaling | 458 |
| Actual child processes | 26 |
| Recorded engineering checks | 19 passed |
| Measured wall time | 9.67187030399964 seconds |
| New scientific learning-performance claim | None |

## Persistent history

Widths 5, 7, 31 and 256 each ran 64 steps. A second execution for each width
reopened the SQLite file in a new child after step 23 and continued from persisted
native outputs. Every receipt and final state matched the uninterrupted history.
The complete native histories also matched an independent exact `Fraction`
reference. Replaying the original step-7 request after the 64th step returned the
historical cursor-8 receipt, made zero native calls and left cursor 64 unchanged.

## Interrupted transactions

These are actual abrupt child-process exits using `os._exit`, not exceptions that
execute Python cleanup. SQLite used WAL and `synchronous=FULL`.

| Interruption | State/receipt before resume | Native calls on resume |
| --- | --- | ---: |
| Immediately after native execution | Cursor 0, no receipt | 1 |
| After both SQLite writes, before commit | Cursor 0, no receipt | 1 |
| After commit, before returning a reply | Cursor 1, one receipt | 0 |

All three recovered to the expected native state at cursor 1. Re-execution before
commit is allowed because the kernel has no external effect. The guarantee tested
here concerns one committed state effect, not one execution of pure computation.

## Owner boundary and version change

The adapter's state and receipt rolled back with a synthetic caller's consumer
marker. The same operation then recomputed and committed once. Two competing
requests with the same predecessor produced one accepted transition and one stale
refusal. Two identical requests produced one transition and one receipt replay.

Changing the snapshot/generation refused implicit state reuse. An explicit reset
was itself rolled back once, then committed and replayed. It zeroed eligibility,
preserved cursor 1, bound the new snapshot and permitted a correct next transition
at cursor 2. Conflicting invocations, corrupted state/receipt bytes, and altered
source/manifest/archive/cached-artifact identities were refused.

The standalone runner uses a synthetic transaction caller. Connection to the
original `CellOwner` belongs to the companion joint-adoption integration evidence;
this report intentionally keeps `existing_CellOwner_in_this_fixture=false`.

## Raw evidence and reproducibility

- [Original report](evidence/run_01/REPORT.json)
- [Execution record](evidence/run_01/EXECUTION.json)
- [Archive inventory and all hashes](evidence/run_01/MANIFEST.json)
- [Raw SQLite files, child inputs/outputs and native journals](evidence/run_01/raw_state_run.tar.gz)

The archive contains 143 original files totaling 4,105,172 uncompressed bytes.
Its SHA-256 is
`abf182c474b8d801eca6154c0a29fc45513e8c78de05fa2c5eb5bce6d5090aff`.
All archived member bytes were read back and compared with the original run.
Five reconstructible admission fixtures or duplicate cached artifacts are listed
separately in the manifest, including their exact sizes and digests. No raw state,
receipt, child execution log or native observation is omitted.

The result does not establish power-loss behavior across filesystems, a distributed
transaction protocol, live RX identity, useful learned credit, complete native
Cell execution, production installation or RSI. Bounded L1 state also does not
imply contraction; the companion stability analysis distinguishes those claims.
