# Read-only successor for the completed two-half owner qualification

The original frozen harness remains unchanged and its `ndu_owner_qualified=false`
is preserved. The actual Runtime accepted and fully restored both fixed halves.
The two failed harness checks required complete per-world JSON equality with
32 earlier two-world requests. Exactly 21 fields differed: the resource metadata
`maximum_augmented_states`. No value, action, graph, cost, identity, acceptance,
inverse or journal check differed.

The actual compiled `policy_ndu.rs` (9997311c8b...) computes the remaining cohort
budget as `131072 - augmented_count` before each world. The actual compiled
`policy_ndu_graph.rs` (3c7e314a1f...) uses `min(remaining, 65536)` and reports that
limit. Thus equality to the old pair-local limit of 65536 was an overstrong
harness expectation. This successor does not remove the field or loosen a cap.
It checks the exact formula separately for every old pair and every new half,
and checks every actual state count remains within the resulting limit.

This single read-only program verifies the complete retained owner and reader
results, original frozen plan, exact input bytes, compiled source inventory,
existing binary, both typed requests and full responses, actual immutable
candidate and inverse files, and the actual durable intent/completion files.
For each world it replaces only the expected metadata limit with its exact
source-derived value, then requires complete JSON equality. All other original
identity, quality, effect and inverse requirements remain unchanged. Both halves
must have strict positive mean, and the exact 64-root mean and complete native
and augmented counts are recomputed with rational arithmetic.

The original result and all false checks are retained as historical evidence;
success of this successor is a separately named qualification. It is not a
rerun or retrospective mutation of the original plan. There are zero RPCs,
model forwards, optimizer calls, entropy draws, new candidates or effect calls.
The only writes are a new independent audit directory, compact result and an
archive of already existing evidence. The existing owner directory is read-only.
The audit is bounded to one CPU, 512 MiB, CPU 45 seconds and outer 60 seconds.

This verifies the two observed transactions and finite TRAIN reference scope.
It does not repeat the underlying graph calculation, simulate power failure,
prove all real costs, authenticate a market law or change any live pointer.
