# Process control latency: source-bound read-only review

Status: STATIC_POSSIBLE_PATHS_ONLY. No incident root cause is established. No service restart, permission change, task cancellation, deployment or scientific replay was performed.

## Source boundary

Reviewed repository TrillionniumFoundation/hepta-runtime at a0a018255284f3b6f1a99c2bf095791ecb6b3e74. This is a known frozen research checkout; it is not a proof that the current H controller runs this exact executable. Current deployment ELF/config identity and queue/stack telemetry were not obtained.

The principal source is src/mcp/runtime/jobs.rs, Git blob 439cf322d219e33703275d05768b87959d0d5968, 178684 UTF-8 bytes, SHA256 11a9ee285231c15b150bca5081ac028bc37021a755df93c54e8d4e71fd805393. Full source snapshots and their source identities are retained by Git and the local review copy. This review changes no production source.

## Observations that motivated this review

A host_health call could authenticate SSH and return a fixed response while several process start/status/list requests returned much later or timed out at the tool boundary. Later original-key reconciliation and original job status succeeded. One source-only task had already completed before its delayed acknowledgement was recovered. Those observations distinguish delayed control delivery from a failed scientific computation; they do not identify a specific lock, kernel stall, network component or deployment revision.

Our original cache build job 1a237624859-e37d-87c was observed running after recovery. Original metadata job 1a237675c43-e37d-8dc was independently read as authoritative succeeded/exit0/full output/durable. It was not relaunched. The original metadata artifact SHA is 3011aee8b5d7a3fe668c5ec631aadfa970f55a21f009dcf5a1dbc6d4a94a1dfc.

## Lock and ownership findings

1. start_lock_in (jobs.rs 230 onward) indexes an async launch lane by the exact (host, optional idempotency key). The small global START_LOCKS map mutex only finds or inserts a weak lane reference. It is not retained across SSH. Different nonempty keys do not share that lane.

2. find_idempotent (1623 onward) holds REGISTRY_ACCESS.read during the original local registry scan and identity/epoch verification. save_record_with_registry_gate (295 onward) holds REGISTRY_ACCESS.write during local record publication, including its durability barriers. The inspected functions contain no SSH await under this global RwLock. Slow local I/O or a long read scan can still delay writers; this is a latency possibility, not a demonstrated lock cycle.

3. run_registry_lookup and run_start_io use tokio::task::spawn_blocking followed by an await with no separate outer queue deadline. run_start_io transfers the exact key guard and effect-owner admission to the physical writer before awaiting. This retention deliberately prevents caller cancellation from releasing authority while a write may still complete. Cancelling the caller cannot safely be described as cancelling the writer or remote job.

4. read_reuse_status drops the per-key lane before its SSH read only for an already launched, non-retry identity. Uncertain identities keep their lane while reconciling. Public status_job calls check_ref then status_observation, without acquiring a launch lane or scanning every idempotency binding.

5. The global jobs AUDIT_LOCK is held while append_audit_at_with appends and performs mandatory fdatasync, and, on a cold binding, directory synchronization. start receipts and public status/read completion await this local audit path. A delayed audit append can therefore delay delivery of an already received remote result. No audit-lock-across-SSH path was found.

6. server.rs process_list_page calls spawn_blocking around jobs::list_jobs_page. The latter uses the bounded inventory cache and continuous read-only worker. It performs no SSH, launch reconciliation or jobs AUDIT_LOCK acquisition. Its worker has a 30-second logical observation budget and 5-second chunks, but those source checks do not prove a bound on waiting for an underlying OS I/O call or for the outer blocking-pool task to begin. Pending polls reuse the same original observation and do not restart it.

7. health.rs runs a directly awaited fixed SSH challenge with a ten-second timeout and does not use the job registry, launch lanes, jobs completion audit or the server's blocking inventory wrapper. Thus blocking-pool pressure/local durability waits are concrete mechanisms compatible with a responsive health call and delayed process APIs. Compatibility is not attribution. In particular, AUDIT_LOCK alone cannot explain list_page, because list_page does not acquire it.

8. ssh.rs retains an original deadline through encoding, queueing and transport; ssh_direct.rs checks that deadline before final entry and wraps result reception in timeout_at. No independent host-wide launch mutex was found in that path. This does not prove the deployed configuration selected that exact transport path.

## Recovery and cancellation boundaries

An already known job ID is observed through the official process_status/process_read using its original host. An original process_start key may be reconciled only with the identical complete request; authoritative reused=true/retried_launch=false is evidence of observation, not a second workload. The source allows narrow isolated jobctl launch reconciliation for particular pending/failed records, so generic statements that every repeated process_start is purely read-only would be incorrect.

The operation_cancel tool accepts an immutable owned read-operation ID and only requests cancellation of that read future. It does not prove remote work stopped and cannot undo effects. A lost operation-start acknowledgement with no retained operation ID is not sufficient authority to invent an ID or kill a process. No operation cancellation was attempted in this review. Durable job process_cancel is a different capability and was not used.

The resumed original metadata and build observations require no service restart, registry mutation, permission relaxation, new key or scientific resubmission. Uncertain identities remain uncertain until an authoritative original receipt is available.

## Scope and next diagnostic evidence

There is no evidence here sufficient to call the incident a deadlock, blocking-pool exhaustion, SSH failure, fsync failure or memory pressure. The existing registry async tests explicitly exercise executor responsiveness while a local lookup is blocked and retain original ownership after caller cancellation; that demonstrates intended isolation, not the live controller's queue occupancy.

A future narrowly scoped diagnostic should bind the deployed source/binary/config, timestamps at blocking-worker submission and actual entry, registry lock wait versus scan duration, audit-lock wait versus fdatasync duration, and remote ACK reception versus final response delivery. It must record counts/durations rather than private argv, credentials or payloads. Such instrumentation would need isolated review and controls before deployment. No speculative production fix is proposed as proven necessary by this incident.
