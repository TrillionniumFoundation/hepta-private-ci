# Scientific group-commit profile v4

This is a new, explicitly opted-in recorder for frozen pure numerical and read-only research callbacks. It is not a replacement for an external-action transaction log. The old Dense v3 result remains FAILED. The old per-tick durable-intent semantics and the earlier eight-case qualification do not apply to this format. No Dense/encoder/model is executed by this qualification.

## Three states and bounded groups

`Meter.calls[*].returned` and `returned_calls` advance when the callback actually returns. A complete typed graph appended to the file advances `recorded_returns` (`returned_snapshots` is its explicit compatibility alias). Only a completed group fsync followed by complete, contiguous, byte-for-byte hash readback advances `completed` and `retained_by_role`. A recorded callback whose group fails stays recorded and not durable. A callback that returned before a partial return frame remains actual-returned but not completely recorded.

Ordinary groups contain at most 32 complete frames and at most 8 MiB. A streamed frame that exceeds 8 MiB is an independent singleton group; the unchanged per-frame bound is 67,108,863 bytes. During a new open frame, the writer may flush only preceding complete frames. The partial open frame is never acknowledged. Group and frame counters refer to the original frames; a flush does not invent or omit any event or numerical return.

The durable prefix can only increase. `pending_records` and `pending_array_cache` contain provisional identities tagged with the originating complete-frame sequence. Same-group references may use them. They are moved into the published dictionaries only after the writer's acknowledged sequence covers them. Every independent F64 array snapshot rereads the current original words and computes their hash before lookup. Same-frame aliases retain the old explicit object-reference behavior. Cache hits skip duplicate NPY construction, not the fresh original-word read/hash.

`Store.capture` and `Store.event` can return after structural append and before durability. This new contract permits the next frozen pure callback to run within the bounded group. It does not promise durable intent before each numerical tick. `Meter` requires an explicit fixed operation-name declaration; that declaration is a source contract, not a sandbox or proof that arbitrary supplied callbacks are pure.

## API and checkpoints

Use `Store(..., pure_profile='pure_research_group_commit_v4')` and `Meter(store, pure_operations=...)`. `store.flush(reason)` acknowledges complete pending frames only. `store.readback_checkpoint()` flushes all complete frames, rereads the entire snapshot and creates `READBACK_CHECKPOINT.json`. This fixed create-only name can be successfully published exactly once per Store. Later legitimate appends make it stale. `store.close()` independently flushes and rereads the final complete data and attempts `GROUP_CLOSE.json`.

Checkpoint publication writes a private `.NAME.pending` file, fsyncs and reads back those complete bytes, atomically links the absent final name, removes the staging duplicate, and fsyncs the parent directory. Success requires the final file to have one link, the temporary name to be absent, and exact final readback. The records directory entry and log name also have explicit directory syncs. Already-existing owned ancestors remain the caller's responsibility; this is not a whole-machine power-loss theorem.

The metadata document describes group-data acknowledgements already observed. A metadata write or directory-sync failure is a fatal finalization error even if all data groups are durable. It does not roll back those data acknowledgements. A partial staging file or complete but unconfirmed final metadata file remains preserved. `STORAGE_FAILURE.json` records the failure through an independent channel. Repeated `close()` after failure refuses without retrying I/O. If that independent failure channel also fails, the external process outcome still prevents adoption; a marker's existence alone never authenticates a successful producer.

## Reader and consumer gates

New magic is `HN4GC04\n`; the old reader is not silently upgraded. `scan_log` checks structure and content and explicitly makes no durability claim. `read_captures`/`read_events` require a matching complete CHECKPOINT or CLOSE, validate every group boundary/hash and the whole-file hash, and reject a failed marker, partial tail, stale checkpoint or extra unACKed complete tail. The reader's manifest explicitly says it is not a producer-success claim.

An in-process readback can use the successfully returned checkpoint before the job terminates. An external final consumer must additionally bind the exact published source, actual successful child and normal terminal, PROCESS/RESULT, complete archive and single-link matching CLOSE metadata. Neither a self-described JSON status nor valid file framing substitutes for those actual outcomes. Old prefix consumers must retain the original old-format reader closure under explicit module aliases.

## Failure accounting

The before-next-operation deadline/raw gate prevents new work. Finalization may still preserve paid returns and flush a healthy complete prefix. A poisoned write/fsync/readback group is not retried. Its complete pending frames and any partial open frame remain outside the acknowledged frontier. Actual requested, attempted, returned, failed and refused counters are separate from recorded and durable IDs. A lost process without final observed counters leaves UNKNOWN exposure; a missing or unACKed intent is not proof that no callback ran. A normal success requires all actual returned callbacks to have complete recorded and durable snapshots, no open call, no pending group, matching final metadata, full readback and successful outer archive/terminal.

## Fixed qualification and scope

The ten fixed cases cover: pending reuse/current-word mutation and grouped tick; partial tail; fsync failure; readback failure; 32-frame boundary; 8-MiB byte boundary; oversized singleton under the unchanged 64-MiB bound; deadline finalization; close-metadata partial write; and post-link directory-sync failure. Each actual return/error is first retained through the independent original channel. Five deliberately failed recorders are expected evidence inside this pure qualification; they are not successful producers.

The planned totals are 26 attempted captures, 25 complete captures, 18 durable captures, 39 events, 65 attempted frame sequences, 64 complete frames and 57 durable frames. Group fsync totals are 15 attempted/14 returned; 13 groups are acknowledged. These exclude header, directory and independent-evidence syncs, whose real work is still charged to the process. Literal Meter calls are 13 requested/12 attempted/12 returned/0 callback failures/1 pre-call refusal. The actual outcomes remain unknown until the published candidate is run once.

The eventual Dense integration retains 9 dynamic plus 1 static tree, 2 full VJPs, 4 finite differences, the original numerical thresholds and 600-second work budget. This pure qualification neither runs that matrix nor establishes that it will finish within the budget. Encoder recovery must separately bind its own numerical/input/1200-second contract.
