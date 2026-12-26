# Decide before buying a map

Use the previous final publication experiment. All 32 keys in
the upcoming window are public. Identities are specific to
the scheduler. A query lists keys, not prices. It discloses
which keys have final quotes, so the scheduler must be trusted
with this information. The reply must arrive before corrective
prices are sent. The broker resolves only the current window.

## Charges

For n active prices, send the current barrier in one byte and
a one-byte ordinal in the sorted list of 32 keys for a single
question. For multiple questions send a reserved ordinal and a
four-byte bitmap. For the reply send the barrier followed by
n three-bit endpoint numbers, zero-padded to whole bytes. An
acknowledgment is the accepted barrier or a negative marker.
A successful operation therefore costs 5 bytes at n=1. Any
other n costs 8 + ceil(3n/8) bytes. Charge three writes, including
the acknowledgment. A missing reply incurs only the request
and one write. A late or stale reply still incurs the reply and
negative acknowledgment. Failed resolution restores the full
corrective prices.

Each nonroot endpoint must know any exact price it helped win.
It may already have sent that price. At a given window, let u_i
be its number of missing final prices and m_i the number that
are compulsory for its own winning bids. The broker can compute
both before knowing any buyer identity. The canonical additional
byte function for the final correction packet is

    L(0) = 0
    L(1) = 4
    L(k) = 1 + 2 [k >= 4] + ceil(25 k / 8)    for k >= 2

The original prefix, including any simultaneous invitation,
is unchanged. Actual correction bytes are checked against
the old codec when each bill closes.

## Precommitment bound

The full correction cost is B = sum L(u_i). With an address
response, the cost is sum L(m_i + x_i). Each additional target
can add at most one correction and each endpoint can be the
buyer of at most four keys. The enrollment assumption is one
query per endpoint per batch, four batches per window. Thus

    0 <= x_i <= min(4, u_i - m_i)
    sum x_i <= n.

Maximize sum L(m_i + x_i) over these integer constraints by
dynamic programming on the number of endpoints and assigned
corrections. The initial empty assignment costs zero. For each
possible total count at the next endpoint, try all permitted
increments up to four. The maximum U is an upper bound because
not all count assignments must respect the individual prices
or the per-batch assignment. The charge for an extra group of
three writes is 3c. Buy only when

    B - U - packet_bytes(n) > 3c.

This suffices to improve the modeled bill on a timely correct
response. The gate may decline profitable queries. It provides
no guarantee when outcomes or supplier identities change, a
packet expires, the assumed calendar is wrong or delay has a
price. The sparse workload is especially relevant. At n=1,
even a 28-byte full fanout cannot cover 5 bytes plus three
writes priced at 8 each.

## Timing and failure

The reproducible timers cover local integer computation, packing,
an in-process scheduler callback and decode. They do not include
network transit, waiting for an unavailable service or an actual
remote clock. For a window with remaining slack s, local decision
and codec time h, and round trip r, the map must return within
h+r <= s before waiting for any separately budgeted correction
delivery. The final acknowledgment is sent after accepting or
rejecting the map. If the application requires acknowledgment
arrival before continuing, charge that extra delivery too.

The experiment exercises a wrong but current rotation as well as
a missing, expired and late response. It includes all pricing
requests in failed scenarios. A ticket can finish once. Stale
replies cannot reinstall a map for a completed ticket. The stale
case uses an earlier barrier tag, not a current tag with an older
assignment. There is no proof of clock integrity, end-to-end
atomicity, or truthfulness of an external address directory.
