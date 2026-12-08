# New event continuation profile: history first

The old coordinate capsule and native request V1 remain fixture-specific and
unchanged. This new profile is a research qualification, not production
admission or inherited task utility. A later checkpoint must have a distinct
schema and include history in its complete component manifest, so an old V1
loader cannot silently consume state driven by different events.

An immutable input contains all original FP64 event bytes in **time-major**
order, the exact field meanings, 25,000,000 ns input period, episode identity
and stable batch member roster. The five fields are payload A, binary write A,
payload B, binary write B and an always-zero query field. Payloads are finite
and bounded by one. A raw original NPZ is batch-major; its arbitrary file hash
cannot itself serve as an appendable physical-history prefix.

The prefix is a domain-separated hash chain over the identity header, explicit
frame index and each entire batch-by-five frame. A continuation must bind the
complete source checkpoint, preserve every already-consumed frame and member,
start at its exact clock and end at an aligned available frame. Complete input
bytes and their whole-file digest are retained for every request. The prefix
digest supplements these bytes rather than replacing them.

Changing a future, not-yet-consumed frame is a new input request with its own
digest. Changing an already consumed frame, member order, episode, field schema,
start clock or unaligned target is rejected before any model step. Reset is not
implemented by this profile: it needs a new episode with separate local and
owner-monotonic clocks and cannot be represented by decrementing an old tick.

Phase 1 tests only parsing and history arithmetic using the existing four-row
fixture. It creates a deterministic two-frame development intervention; this is
not an independent task population or utility experiment. Phase 2 will connect
the full-state numerical backend, with source, parameter, coordinate, geometry,
prior and runtime identities preserved. Phase 3 will freeze and execute fresh
OS-process continuation/readback, compare segmented and uninterrupted execution
of the same new stream, and record all duplicated comparison steps as cost.

No existing HCSN negative result is removed; the six-seed clock status remains
five observed plus one UNKNOWN. New input compatibility cannot establish
new-task learning, structural net benefit or recursive improvement.
