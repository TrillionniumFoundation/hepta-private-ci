# Funds and retransmissions on an ordered star

The [previous communication order](../direct_flight_desk_live/PROOF.md)
and complete frame parser remain in force. At the beginning of
each deployment the root sends its initial permission bit as
one byte, or a two-byte initial balance for amount mode. The
recipient echoes the field before service. Both directions are
dedicated writes. A deployment without an attempted map still
pays this cost. The external allocation separates this setup
from the service credit. The full broadcast control needs neither
field. Each deployment is independent. There is no ledger
carried from another placement.

## Ordered service

The scheduler receives ordinary corrections first. It recovers
the same active prices as the root. A pair triggers an attempt
and a previous acceptance also allows a single price to trigger.
Use the active frame width computed independently on both sides.
Before authorizing a reply, verify the current permit or exact
credit. Suppress an unaffordable reply without reading or
issuing one. A successful decision closes permission pending
the next receipt. The trace of observed widths and activations
is compared to the root trace and a separate evaluator.

Basic authorization costs two reply bytes, one unit for the
status appended to the next support frame, and eight for one
extra write. The root charges eleven before reading the address.
An application drop consumes the whole transmitted response and
also charges the eventual negative status. Fallback sends all
ordinary corrections and releases zero credit. The imposed
one-retry case always drops that first response, then sends
one byte naming the active window and requires the scheduler
to repeat its previous reply once. Charge one extra signal byte,
two replay bytes and sixteen for those two writes. Prepay 30
before any response. The recovery case never authorizes a
response with the cheaper 11-unit threshold. No saved byte
from the current correction can fund this recovery.

After resolving an address, use each endpoint's actual proposed
prices to reconstruct the full and selected correction lengths.
The difference across six peers is the realized saving. It is
independently checked against the difference of the full stream
price ledgers. This is an internal transfer accounting unit.
Credit becomes available to the next decision only after the
required receipt. Send either the exact narrow amount or the
status and Boolean affordability predicate in the same one-byte
field using the [previous grammar](../direct_flight_permit/PROOF.md).
The retry permit tests affordability at 30, while the normal
permit tests 11. The next barrier consumes the byte before any
new scheduler decision including a terminal frame. The service
does not allow other changes to the account.

## Interrupted cases and limits

The parent endpoint or recipient can close the stream before
a mandatory field. The process harness omits either the
dedicated retry signal before transmission or the deferred
permit after sending the enclosing frame. It requires an
explicit incomplete result from endpoint one. It cannot
roll back previous grants and cannot infer that the remaining
parties received a disconnection notice. No completed invoice
is accepted on an interrupted path. The reporting pipes and
child timing records are separate from the service links.

The recipient logic receives its own task stream plus the setup
wire field. The parent has access to the aggregate test fixture
for harness preparation. Forking on one host provides no isolation
guarantee. Deliberate application drops are not lower-layer
transport failures. The setup, account and release conditions
are trusted. No external demand, proof of payment, network
latency distribution or inference of true reliability is implied.
