# runtime/memories.rs — complete semantic read

Fixed baseline 85f378d4738b655294ff3b31647a2817ba87232c.
Blob c23494b97494141879154d6c2341ad552a3eee7e; 203148 bytes; SHA256 1479be4b0dcb2814322bb44be26ba0bdae785b9040e37a51223302dea8ffa1d6.
All 5691 lines were read in continuous ranges recorded in FULL_READ_LEDGER.json, including all 40 existing tokio test definitions. No tests, queries or model code were executed.

## Actual state and ownership contracts

MemoryStore owns two different SQLite pools: generated memory/jobs and authoritative thread metadata. Clear, usage increments, stage-1 success/no-output and the relevant enqueue operations use the memory transaction. Startup selection bounds the state query before memory probes and calls the actual claim operation. Stage-1 claims use BEGIN IMMEDIATE and guarded INSERT/UPDATE with an atomic running-count predicate; a stale token cannot finalize after takeover. Phase-2 singleton claim also uses BEGIN IMMEDIATE. Retry exhaustion is intentionally not a phase-2 permanent gate: an existing test explicitly requires later phase-2 retry.

Success marks the phase-2 baseline by exact thread/source watermark. It does not mark a newer row as selected merely because the thread ID matches. Failed finalization's fallback matches an unowned or same-owned job, not another replacement owner. These are counterevidence against broad claims that all memory ownership is unfenced.

The recall query selects one exact thread and bounds UTF-8 summary bytes in SQL before extension materialization. It checks memory-enabled/workspace state before and after the separate memory database read. That is a bracket, not one cross-database atomic transaction and not a guarantee that permission cannot change after return. The physical provider caller must repeat its own admission. Existing tests cover the between-read disable hook.

## P1: mutable OFFSET pages are not one memory snapshot

get_phase2_input_selection, lines 555–666, orders by usage count, usage time/source time and thread ID. It reads each LIMIT/OFFSET page directly from the pool. It checks state eligibility between pages, then separately re-reads selected payloads. There is no memory read transaction spanning these operations.

A reachable source interleaving for n=2 is:
1. Initial ranked rows are X (disabled, count 4), A (enabled, count 3), B (enabled, count 2). All are nonblank/recent; other tie-breakers are immaterial.
2. The first memory page materializes X and A. State eligibility leaves selected_keys=[A].
3. A concurrent normal citation records B three times (or three successful citation updates). B now ranks before X. This write uses the memory pool and does not take the phase-2 job lease.
4. The second page at OFFSET 2 now returns A. The code appends A again and stops at n.
5. Both payload hydrations find the same A/source row; sort does not deduplicate. The returned input is [A,A], although every legitimate top-two enabled snapshot contains A and B.

The production consumer is memories/write/src/phase2.rs::run: after acquiring the global phase-2 lease it calls this exact selector, then syncs rollout summaries and rebuilds the raw-memory file from the returned vector. The actual concurrent writer is core/src/stream_events_utils.rs: completed assistant items with memory citations call MemoryStore::record_stage1_output_usage. That writer has no dependency on the phase-2 global lease. The core memory_usage.rs module is only shell-read telemetry and is not the ranking writer; it is preserved as counterevidence against using its name as a call-chain proof.

This is a source-reachable interleaving, not an observed production incident or an executed regression. A consistent read transaction over memory candidate pages and selected payload reads is the proposed minimal closure. Keep authoritative state eligibility checks unchanged and explicitly retain the cross-database limitation. Dedup alone avoids one symptom but does not restore a coherent selected set; a mutable keyset cursor alone also does not provide snapshot semantics.

## Other findings and limits

list_stage1_outputs_for_global fetches all nonblank payload rows before filtering and stopping at n. This is an API allocation risk, but the complete production phase-2 caller uses get_phase2_input_selection instead. Indexed default-main search located only the definition and a reset test; search is not exhaustive reachability proof. It is not promoted here to an established production P1 or mixed into the snapshot fix.

record_stage1_output_usage intentionally increments duplicate IDs multiple times. An existing test expects the A,A,B,missing input to update three rows. The proposed pagination fix must preserve this contract.

Retention preserves selected rows and job watermarks and bounds deletion count. State/memory split operations such as marking a thread polluted and then enqueueing are not one database transaction; already-polluted retry is deliberately supported. No new permanent failure or crash durability claim is made.

Existing tests cover claims/backoff/takeover/counts, startup cutoffs/limits, recall eligibility/byte bounds, ranking/retention, source-watermark selection, global cooldown and failure fallback. They do not lock the specific page-reordering schedule above. Their definitions are reviewed; all execution status here is UNRUN.
