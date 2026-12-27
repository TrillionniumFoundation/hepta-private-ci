# Causal scheduling of independent outstanding groups

Freeze the direct_compose_loop inputs, training-fixed order, three slots
and attached-length state decisions. Use only TCP loopback and unprepared
worker candidates for this run. Do not move any archive byte across hosts.
Measure serial processing with the original wire protocol as a reference.
Compare it with 1, 8 and 32 pending task groups using an explicitly indexed
multiplexed protocol. These are already available requests. No assumption
about an arrival distribution or the time to fill a window. Independent
dispatch contexts share a worker process, stream and public fixed
controller, never a candidate record, a history dictionary, a mutable
simulator overlay or an equality decision across tasks. Preserve every
third-slot request, all state queries, acknowledgments and final selections.

Use raw and zlib per state. Do not compress multiple groups together.
Advance each task by at most one outstanding query per dispatch wave,
merge outgoing commands for the same recipient and return ordered replies.
Make all commands explicit for any group after its first request. Verify
that each emitted activation and state query, returned metadata, decoded
canonical bytes and final decision matches the independent serial oracle.
No unopened field, label, future task, or oracle outcome may influence an
activation. Abort on invalid framing, duplicate requests, stale state, or
missing terminal consumption. No retry, late replacement or background work.
List the coordinator-visible costs of later activations separately from
initial requests, plus acknowledgments, explicit indexes, launch, shutdown,
barrier traffic and the worker's private fixture and telemetry pipe volumes.

Run one cold observation per configuration, then five counterbalanced
or cyclic observations on persistent workers with all eight configurations.
Count application bytes both ways, send operations, synchronous waves,
decoded frames, CPU, batch wall time, groups per second, coordinator
completion latency and the latency if earlier groups must finish first.
Report latency both from window dispatch and from initial backlog availability.
Check the timings as descriptive measurements under host contention.
Use isolated synthetic transport tests before the archive measurement.
Publish no raw group or process identifiers, candidate states or arguments.
