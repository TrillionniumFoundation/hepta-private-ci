# Exact changes from a common base

## Observable state and assumptions

At each four-round publication all eight endpoints start from the
same 384-bit table a. There are 128 directions with three seat bits
each. Each endpoint i knows a, its own provisional table bi and
its own scheduled link. It does not need the other endpoints'
requests, prices, partial records or availability masks. Within a
date each direction has one truthful support mask d. A complete
direct reply replaces all three old bits by d. A transfer leg
reports a positive subset of d, possibly different across cells
and rounds, and can only add those positive bits. The existing
algorithm keeps a cumulative per-day register to suppress duplicate
records. Preserve that local register. No replay of historical
prices is used in the delta reduction.

## The reduction

Consider one bit, with initial value x and same-day truth y. A
partial observation cannot clear it or set a false positive.
A complete observation replaces it by y. Therefore:

* If x=y, all provisional values stay at x.
* If x=0 and y=1, only a received true positive or a complete
  observation can change the bit. The merged value is one exactly
  when at least one provisional value changed.
* If x=1 and y=0, no truthful partial observation can set it or
  clear it. The merged value is zero exactly when some endpoint
  received a complete observation that cleared it.

The shared table may have both new and stale bits in the same
direction. The proof does not assume that the actual table grows
monotonically. For instance old 101, truth 110, a partial 010,
a partial 100 and a complete 110 produce provisional 111, 101
and 110. Changes are 010, 000 and 011, whose union 011 converts
101 to 110. A partial observation containing fewer positive bits
does not erase any earlier true bit.

Let di = a XOR bi be the changed-bit mask and D the bitwise OR
of all di. At the root the exact new table is a XOR D. The
recipient already has bi, so the only bits still needed there
are D AND NOT di. Applying this mask by XOR to bi yields a XOR D
because di is a subset of D. A repeated report from another
endpoint still contributes once through OR. Combining changes
with XOR across senders instead would cancel duplicate positives.

Within a fixed day, a fact already reported and therefore removed
by the existing cumulative suppression cannot cause a change at
the next barrier. Once a bit reaches its truthful value, the
three cases above show it remains there until the day changes.
Thus the changed directions at i are contained in the keys the
existing method would send. At date rollover discard day-local
evidence and start again from the previous final common table.
Induct on publication boundaries. All provisional decisions
between them, completed public tables, prices, purchased responses
and later actions are unchanged. No assumption about serving a
profile only once is needed.

## Cost and framing

Both directions retain the existing two-byte sequence and
one-byte count header plus a two-byte receipt on the established
dedicated link. A changed direction consumes seven index bits and
three nonzero change bits. In increasing direction order append
the ten-bit words least significant bit first, final unused high
bits zero. For n from 0 to 37 the body is ceil(10n/8) bytes.
From 38 onward use the full 48-byte changed-bit mask with count
255. The alternatives tie at 38. Empty changes still cost five
bytes per acknowledged direction. Canonical decoding rejects
invalid counts, out-of-order or duplicate directions, zero
changes, incorrect length and nonzero padding.

For an uplink with n active directions out of m previously queued,
n ≤ m and the new body costs at most 2m. For downlink i, the
directions in D AND NOT di form a subset of those in D. If D
has k changed directions, the new body costs at most min(2k,48).
The old body with sparse two-byte records and dense fallback has
exactly this length. Both guarantees apply to each individual
message, including the saturated case, before summing any costs.
The same 3,080-byte initial setup is assumed for a fixed codebook
and protocol negotiated out of band. It cannot cover a new
negotiation on a mixed-version link.

A general one-direction change has 128 × 7 alternatives for a
fixed public table. All are possible when a complete direct reply
is allowed, so ten bits are necessary for a uniform fixed-width
identifier of one such change. This is not an entropy bound on
batches or on a known policy's restricted support.

## What is lost

A common snapshot, fixed ordering and a single outstanding
application per link are preconditions. A repeated *frame* must
not be XORed twice. A two-byte sequence has meaning only under the
current setup and expected barrier with no wrap. Use the header
for expected-sequence comparison, consume the pending frame once
and acknowledge after installation. If interrupted before
acknowledgement, report no confirmed delivery. Restart requires
reestablishing a common table and fresh context. This experiment
does not implement a restart protocol. A receiver applying a
tailored change to a stale public table can diverge even if that
frame is structurally correct. There is no independent clock
correction or per-frame version exchange.

A complete report equal to a and no report produce identical
deltas. The reducer cannot reconstruct provenance, rewards, or
all inconsistencies detectable from full observations. Conflicting
reports such as a complete zero with a positive bit for the same
date violate the model. No guarantee applies then. Keep the
original receipts wherever that distinction matters. Adding
cross-check traffic changes the accounting.
