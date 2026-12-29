# Versioned persistent Q24 session with explicit loader lifetime

## Purpose

The retained phase wrapper executes the existing HIA Q24 ELF. Its original
`NativeSession.close()` removed a temporary directory but did not explicitly
release the dynamic-library handle. That driver is part of the checkpoint
binding, so changing it in place would invalidate previously published states.

`session_v2.py` is a separate driver. It retains the original numerical wrapper,
ELF, profile, table, state encoding and eight output words. It serializes native
calls and close, unloads an owned handle exactly once, and releases the temporary
snapshot on normal close and constructor or native-call exceptions.

The original `state.py` remains byte-identical. Its retained SHA-256 is
`844cfc64faf24a5df92d8874875d7e8c30ad2b8604bcc76c1666de9ecc521f0d`.
This separation is required by the existing source-bound checkpoint contract.

## Explicit migration

An ordinary v2 restore accepts only its own driver binding. It does not silently
reinterpret a v1 checkpoint. To continue a retained v1 state, the caller provides
a separately held checkpoint reference and a new branch identifier:

```python
from tools.hcsn.native_stem_20261229.session_v2 import NativeSession

with NativeSession.fork_retained_v1(
    old_checkpoint,
    expected=caller_held_reference,
    branch_id="managed-continuation",
) as session:
    state = session.inspect()
    outputs = session.advance(
        controls,
        expected_next_event_index=state["next_event_index"],
    )
    reference = session.checkpoint(
        new_checkpoint,
        expected_next_event_index=state["next_event_index"] + len(outputs),
    )
```

The migration requires the exact retained driver identity and all existing
kernel, wrapper, table and profile bindings. It validates bounded canonical
checkpoint bytes, caller-held digest, session, branch, generation and event
cursor before loading an ELF. It preserves the physical state, last output and
cursor; increments the generation; records the complete prior reference in
`forked_from`; and binds the new driver. The old file is unchanged.

The caller-held reference is an integrity anchor, not an authenticated
distributed owner capability. Neither the old nor the new driver grants
CellStateOwner, parameter-store, training or adoption authority. The existing
checkpoint schema remains v1 because its fields and serialization are unchanged;
the driver identity and explicit lineage distinguish this migration.

## Actual verification retained in the repository

Two separate new local executions are recorded under
`research/cell_system_review_20261229/native_stem_lifecycle_v2/`:

| Execution | Observed result |
| --- | --- |
| Lifecycle and migration tests | 10 tests passed, 0 failures/errors/skips, 4 returned native calls |
| Independent-process migration qualification | 16 worker processes, 384 returned native calls |
| Managed part of qualification | 256 returned native calls; all managed image mappings removed after close |
| Frozen v1 comparison | 128 returned native calls in isolated worker processes |
| Scenarios | zero, sweep, switching and random |
| Continuation comparison | cloud checkpoint migration with 16 + 16 steps across a process restart, local checkpoint migration with 32 steps, retained v1 with 32 steps |
| Numerical result | all eight integer output words agree in every scenario |
| State result | final v2 checkpoint bytes match between restarted and uninterrupted paths |

Tests cover wrong external references, an unknown old-driver binding, implicit
migration rejection, real image unload, post-load symbol failure, concurrent
close during an actual call, table corruption, an injected FFI exception, and
invalid returned state after an actual native call.
The original checkpoint remains unchanged on rejected migration and on the
tested execution failure paths.

The qualification reads the original published Colab ZIP and the exact submitted
source, both by pinned SHA-256. It extracts only the source's literal payload
with Python's AST; it does not execute that cloud source. All 23 payload members
are validated. The four original cloud-final checkpoint files equal the
independently retained local expected files. The new runs then perform the
migration and continuation comparisons described above.

The older v1 comparison intentionally records that its image is still mapped
after its old close method. Its isolated process exits afterwards. The new
implementation is not retroactively attributed to that old source.

All v2 worker executions in this qualification run locally. The word "cloud"
in a worker name identifies a retained checkpoint originating from the earlier
Colab run; it does not mean a new v2 cloud execution occurred.

Independent review found that the first v2 draft rejected an invalid output
without closing its session. A new regression performed one real native call,
then injected an out-of-domain output. It reproduced that failure against the
first draft. Output validation now shares the same permanent-close exception
path as the native call. The final ten-test run and sixteen-process
qualification were executed against the corrected driver. The earlier
nine-test result, earlier qualification, precise draft sources and reproduced
failure are retained under separate history/run paths; their counts are not
added to the final qualification.

## Reproduction

Run from a complete repository checkout on Linux x86-64 with the retained
native phase artifacts and Python:

```bash
python3 -B tools/hcsn/native_stem_20261229/test_session_v2.py --output /tmp/session-v2-tests
python3 -B tools/hcsn/native_stem_20261229/qualify_session_v2.py --output /tmp/session-v2-qualification
```

Each destination must be new. The scripts use the original archived input
artifacts already checked into this repository. Their result files bind the
actual driver and test/qualification source bytes. The qualification writes
every request, checkpoint, trace, worker receipt and process log.

## Interpretation

These are new executions against original retained inputs. They do not recreate
the 13 previously lost return-run files and do not reuse their missing hashes.
The complete new output archive and member manifest preserve the actual new
execution bytes.

No HIA compilation or proof was rerun in this lifecycle task. In particular,
the older phase ELF does not acquire independent machine-refinement proof from
these tests. There is no runtime-slot change, parameter training, production
owner integration, general foundation-model qualification, or established RSI
gain. Observed local wall time is recorded; complete external research and
model/discovery costs remain unknown.

