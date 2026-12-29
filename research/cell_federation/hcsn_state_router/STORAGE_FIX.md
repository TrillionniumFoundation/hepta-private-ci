# Semantic storage correction after the first failed hybrid attempt

The original a2f370 suite failed at publication after completing its serial
integer-reference trajectory. Evidence commit bebf34de351fa113a855fcdc52ee2267b2c662b6
retains that failure and all costs. No original result is overwritten or promoted
to success. The next representation changes storage only.

The complete logical semantic object has 644 entries and 1,111,113 canonical JSON
bytes. Its data cannot fit the unchanged one-MiB control writer. The replacement
publishes contiguous data shards of at most 128 KiB, then a one-MiB-bounded index.
It retains at most 2048 entries, and all shard data together remain bounded by
32 MiB. The original EVENTS and native-return budgets are untouched.

Each shard carries its ordinal, first-entry offset and complete typed entries.
The index binds every shard's size/digest and the complete logical object's
size/digest. The reader checks exact paths, contiguous counts, canonical JSON,
per-file and cumulative frozen byte limits, descriptor/path identity and complete
logical value binding. It rechecks all observed path identities before returning.
It also reads the prior small direct-JSON format for development-fixture replay.

Publication is create-only. Data shards precede the index; a partial prefix is
retained and cannot be overwritten as a retry. Final readback compares the full
logical object. This is bounded sharded publication, not an actual distributed
owner or proof against arbitrary hostile concurrent filesystem writers.

Tests replay the exact diagnostic body reconstructed from the failed case.
They preserve the old capacity refusal, check complete value equality through
the new representation, reject duplicate publication, reject a real truncated
shard, refuse an oversized declared shard before opening it, and reject a
same-byte path replacement during an opened read. Existing real small trace
comparison fixtures are replayed through the new reader. These checks invoke
no Cell, native kernel or exponential evaluator.

The scientific qualifier, local HIA artifact, prefix-retention code, state-router
numerics, state owner, fixed-point steps, independent numerical oracle and
tracking thresholds are unchanged. Only SemanticTrace persistence and the suite's
semantic-file reader use the new helper. This source change alone executes no
remaining registered case. A separate prospective continuation must bind the
original failure and the posthoc serial recovery before four new child processes
may run. The old serial trajectory is never recomputed for success.
