# Paying for an unambiguous ordinal

For a fixed link, direction and session let N equal 576 or 144,
M divide N, and j be a one-based publication ordinal. The first
frame has phase zero. The phase is (j−1) mod M. The K=4 ordinal
counts publications, not individual batches. Pair a descriptor
d in 0..255 with the phase using the index

    x = d M + (j−1) mod M,

where the remainder applies only to j−1. Keep the rank body intact.
Require a prefix code for all 256 M possible header labels, reserving
the two-byte terminal FFFF on each link. Charge its two bytes even
if the negotiated schedule makes termination predictable. No empty
data frame may be implicit. A decoder on a stream needs a visible
event before distinguishing completion from an indefinitely
delayed packet. An idle timeout is a new timing assumption.

## Complete phase groups

If M is at most 144, a two-byte code is enough. Even M=1 requires
at least one header longer than a byte to accommodate the distinct
terminal. With a one-byte labels, the remaining capacity for two-byte
labels is (256−a)256−1. Thus

    255 a ≤ 65535 − 256 M.

Round the upper bound down to a multiple of M so every descriptor
can cover a complete group of phases at its short length. Emit x
directly for x < a, otherwise the two-byte value 256 a + x − a.
The first byte of a longer header is at least a. Every one-byte
code is below FF. No header is a prefix of FFFF.

| M | 1-byte phase labels | Complete short descriptors | Other headers |
| ---: | ---: | ---: | ---: |
| 1 | 255 | 255 | 2 bytes |
| 2 | 254 | 127 | 2 bytes |
| 12 | 240 | 20 | 2 bytes |
| 48 | 192 | 4 | 2 bytes |
| 144 | 0 | 0 | 2 bytes |

For M=576 no whole descriptor fits in one byte. The total 147,456
labels force at least three bytes in the worst case. There can be
at most 113 full descriptors of two bytes each, as 114 × 576 exceeds
65535. Allocate b = 113 × 576 = 65088 two-byte labels 0..b−1.
Use three-byte integers 256 b + x − b for x ≥ b. This uses 322
additional two-byte prefixes, leaving FFFF and other unused values.
Reject unused values including trailing positions of the final
three-byte block. The same construction attains both bounds under
the fixed complete-group and header-only restrictions. It makes
no claim of optimal average lengths, conditional coding of rank
bodies, or optimality when different phases have different lengths.

## What is lost

For clean sessions the decoder has j as its next local counter.
Check x mod M, recover d by integer division, read its known body
length and validate the original ranked change at j. This agrees
with the three-byte baseline by induction. The terminal appears
only after the last applied reply. FFFF never begins a data frame.
Control handshakes and closure remain separate ordered stages.
The existing 32-byte setup context commits to profile, length and
scope. This assumes identical prior configuration rather than an
extra on-wire negotiation.

For any two positions i and j with 1 ≤ i < j ≤ N, the same data
frame from i is valid at j exactly when M divides j−i. All shorter
nonzero offsets are rejected. With the implicit profile even the
immediate predecessor is ambiguous. With M < N, consider the root
that has accepted M uploads and issued M replies. A delayed duplicate
of upload 1 arriving in place of upload M+1 can pass every local
check and falsely confirm reply M even if the peer has not applied
it. No rule using only the current counter and this frame can
distinguish that history from a valid equal-valued next upload.
A complete within-session ordinal prevents this ambiguity. It cannot
prevent inter-session confusion if streams are reused without a
fresh common setup. None of these codes proves truth or durability.
