# Exact publication from the changes each endpoint already knows

The [deferred single-bit rule](../direct_flight_defer/PROOF.md)
depends on a one-use calendar and a final repair. Prove and check
a stronger alternative with no deferral, no extra rounds and no
additional query rights. This is a functional protocol for a common
read-only snapshot and reliable barriers. Scope is projected support
updates only. No claim of recovering full receipts, detecting
inconsistent participants or proving payment eligibility.

At a K=4 barrier use the last published table and each provisional
table. Send the per-endpoint changed-bit mask. Combine masks with
bitwise OR. Downlink only changes not already applied at that
peer, computed from that peer's own upload. Use the same 3-byte
header and 2-byte receipt as the existing fixed short schedule.
Sparse bodies use ten bits per changed directional triple, dense
bodies 48 bytes at 38 or more changed directions. Specify canonical
padding, count and sequence checks. No endpoint needs future
requests or other endpoints' private evidence.

## Independent verification

Prove the update identity, including active clearing of previously
positive stale bits. Exhaust all consistent three-bit two-reporter
observations and finite closure as needed for eight reporters.
Include counterexamples for disagreeing base versions, contradictory
facts, omitting a clear, confusing sender and recipient bases,
and irrecoverable observation type. Check all sparse/dense count
transitions and full bit positions. Verify byte nonincrease separately
for every uplink and downlink. Build equivalent HIA v9 and optimized
C kernels for eight 384-bit columns. Exercise the same synthetic
frames, malformed shapes and completion status. Record compilation,
native batch execution and Python framing separately. Synthetic
work has no previously unscored inventory inputs.

## Public replay, only after source lock

Use the already exposed mode 11 of the [factorial study](../direct_flight_factor/README.md)
on the two prior rosters and 16 arrival orders by four placements.
Keep the old order apart. Verify the prior action and paid paths,
costs and daily terminal masks. Replay all observed barriers through
both native kernels and the reference algorithm. Compare current
wire, unchanged records filtered only, packed ten-bit broadcast and
the personalized return. Charge every header, payload and receipt,
including empties, and unchanged 3,080 common startup bytes.
Verify exact local reconstruction and no increased individual
message lengths for the final protocol. Report communication savings
and timing tradeoffs separately. No additional inventory labels
or held scoring are needed for this exact state-equivalence test.
