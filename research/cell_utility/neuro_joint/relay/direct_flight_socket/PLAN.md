# Does a shorter transport preserve the single-arm updates?

Use the [frozen selected-arm](../direct_flight_stream/PLAN.md)
trajectory and the same public read-only simulator. The previous
logical ledger used 895,000 bytes including initialization and final
receipts for 56 changed bits. Run actual eight-process local socketpairs
and check complete observations, round decisions, states and costs.
No real network, live user or teacher. This is a functional replay with
a trusted scheduler, reliable ordered local streams, a known roster
and a shared pinned mock inventory.

## Fixed protocol

Seven bidirectional preconnected AF_UNIX SOCK_STREAM links, one per
nonroot peer. The coordinator also serves as the eighth worker.
Measure creation of all socketpairs, process startup, per-cell simulator
state, initial May 16 calls, every actual selected tool call, projection,
encoding and decoding, receipts and close. Share a fixed query roster
and object pins before starting each run. The local benchmark harness
may collect timing and verification digests out of band after completion.
Do not feed them to the protocol. Do not exchange raw requests or
flight identifiers. Count bytes sent on every training link, including
opening and closing messages, confirmation and zero-change frames.

Use the original 47-byte header, 39-byte receipt and 48-byte bitmap for
each initialization upload and download. Include an opening handshake
binding schedule, protocol and peer. Include an acknowledged close.
Then compare all these fixed online modes.

1. Original per-round 47-byte header and 39-byte receipt with all facts,
   including empty uplinks, and 48-byte full downlink to every peer.
2. Replace per-round framing by a two-byte monotone round number from
   1 to 576 and one byte of count. Each receipt echoes the round number.
   Keep the full facts and 48-byte full downlink.
3. Retain short framing. Each peer transmits only cumulative same-day
   evidence records changed by its own latest query. Reset suppression
   daily. Send a 48-byte full table or only changed endpoint masks,
   whichever uses fewer bytes, ties to full. Distinguish with count
   255 for full. An empty delta still requires the header and receipt.
   No peer suppression based on stale predicted bits.
4. Analytical byte floor within the short framing family with one
   acknowledged message per direction per link per round. Do not
   claim a general communication lower bound.

Only the selected tool may run for each request after initialization.
Each peer must process its assigned one-eighth of requests from the
fixed order with no future labels or unselected queries. A round uses
the previous table until all selections are fixed. Replay each mode
twice, reversing mode order and the coordinator's reduction order.
Keep initial and steady-state wall time, process CPU, serialization,
total end-to-end throughput and p50/p95 round time, alongside per-link
directional byte totals. Record the size of extra evidence and table
state under the wire representation. No speed claim from bytes alone.

## Evidence checks

Reconstruct the prior non-clock selected trace and check its published
digest before using old scores. Match every chosen return, scan count,
profile support update and per-round full table against that replay
using post-run instrumentation. Test inconsistent evidence, exhausted
and stale frames, truncation, missing or wrong receipts in isolated
local fixtures. Stop on a bad receipt. An unconfirmed final publication
cannot count as fully delivered, even if a peer consumed it or an
earlier stage completed. Report attempted, locally applied and confirmed
states separately in the interruption fixtures.
