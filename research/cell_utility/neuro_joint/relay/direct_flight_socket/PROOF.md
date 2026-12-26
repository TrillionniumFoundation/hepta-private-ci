# When short state changes are equivalent

The active observer accumulates evidence for one date using the
[earlier join](../direct_flight_stream/PROOF.md). For a fixed cell,
let L be its prefix evidence. Relative to the previous round, send the
new cumulative value for exactly those indices where L changed. The
root's previous same-day evidence already contains the cell's previous
contribution, so idempotence and associativity imply that folding this
message yields precisely the join with the original observation. Any
conflicting new observation still fails the local or root merge. Suppress
only against that cell's observed evidence on the same date. Predicted
bits can be stale and may not suppress fresh evidence.

An incomplete changed entry repeats old positive bits in addition to
new ones. They are already present in the root's decision table or
were resolved by a compatible full direct response. A completed entry
overwrites with exactly the same direct observation as the full path.
Thus the table also agrees, by induction. At a date change the local
and root evidence are both reset and the deployed table persists.
For the downlink, send all differing index-value pairs, including a
zero when an endpoint loses all three bits. The reconstructed table
agrees after applying this overwrite list to the prior confirmed table,
or after receiving the full 48-byte alternative.

The proof assumes reliable ordered streams, matching prearranged
catalogs and a fixed schedule. Opening and closing each link use a
47-byte envelope and 39-byte receipt. Initialization uses an additional
pair of 134-byte exchanges for the two 48-byte bitmaps. There are
576 rounds on seven links with two messages per link. With short
framing each message and receipt together cost five bytes before
payloads. Even with no payloads this family therefore costs

    7 × (2 × 86 + 2 × 134 + 576 × 2 × 5) = 43,400 bytes.

No lower bound is claimed outside this fixed synchronization schedule.
Counting all every-round traffic from the earlier public run gives
896,204 bytes for the long path including open and close. Replacing
only its framing gives 243,020 bytes. Each compact uplink sends at most
as many entries as the full observation. Each downlink record is charged
to at least one changed bit and there are 56 such changes in the frozen
trajectory. Thus 43,400 + 6,084 + 2 × 7 × 56 = 50,268 bytes bounds
the short-delta path on this trace.

An applied message and its sender's confirmation are distinct events.
The receiver reconstructs before returning an acknowledgment. If the
receipt is missing or wrong, abort progress. The publication can have
been applied by the peer even though there is no confirmed publication
to credit. Local receipts are functional instrumentation only. No
identity, delivery on a wider network or payment is inferred.
