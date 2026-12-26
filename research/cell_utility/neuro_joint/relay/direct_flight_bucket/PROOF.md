# Full ordinal range and the price of preserving every body

Each session has a known length N and a dedicated link in a fixed
direction. One complete data frame represents a pair (j, change)
with 1 ≤ j ≤ N and an arbitrary 384-bit mask. All such pairs must
be distinguishable. Assume self-delimiting byte codes without a
free length, timeout, packet boundary, or external phase. Keep a
distinct two-byte terminal FFFF. Every empty mask gets a one-byte
frame. A nonempty mask with prior rank body length k gets at most
k+2 bytes, matching [the K=4 full code](../direct_flight_mux/PROOF.md).

## If rank bodies must stay untouched

Set N=144. One-byte codes for every empty ordinal consume
144 × 256 two-byte slots. Outside these and FFFF there are 28,671
two-byte prefixes. For a header-only code that keeps **all** old
nonempty rank bodies, a descriptor must be decoded before reading
the body. If d of the remaining 255 descriptors get complete groups
of 144 two-byte codes, the other descriptors need at least

    ceil((255−d) × 144 / 256)

more two-byte prefixes for three-byte headers. The total required is
28,545 for d=198 and 28,688 for d=199. It increases with d. Allocate
the first 198 nonempty descriptors directly and the others by the
three-byte extension. This is sharp under the complete-group
restriction. Frames with the last 57 descriptors pay one extra byte.

## Allow reindexing the payload

Let C(n) = choose(128,n) × 7^n. There are exactly C(n) masks with
n changed directions. Every such mask has the same previous rank
body width w(n). Let B(k) sum C(n) over the nonempty populations
whose w(n) = k. There are 48 nonempty buckets. Check independently
that the 48 masses sum to 2^384−1. Kraft's inequality in units of
two-byte prefixes implies

    1 + 256 N + N sum_{k=1..48} B(k) / 256^k ≤ 65536.

The terminal costs one slot. A shorter nonempty word would increase
the left side. This count alone, without any restriction on how
to decode a bucket, excludes N=159 or larger. At 159 the exact
left side exceeds 65,723. All inequalities are verified by integer
arithmetic scaling the sum by 256^48.

For a construction, reserve initial bytes 0..N−1 for the empty
ordinals. Starting at two-byte prefix 256 N, allocate

    W(k) = ceil(N B(k) / 256^k)

consecutive prefixes to bucket k in order. Let r be the mask's
zero-based rank within its bucket. Concatenate the direction
populations in increasing n, with the [prior combinatorial rank](../direct_flight_rank/PROOF.md)
within each. For dense populations compute that rank too. Write
x = N r + j − 1. Add the quotient of x by 256^k to the first
two-byte prefix of bucket k. Append the remainder in k bytes.
The prefix selects the bucket and determines exactly how many
bytes are needed. Reject unused prefixes and any x ≥ N B(k).
Reconstruct j by the remainder modulo N and r by division, then
invert the population rank. Reject any j other than the expected
next ordinal before application or confirmation. This check may
require reading the whole body, unlike a separate ordinal field.

| N | Empty slots | Nonempty prefixes | Terminal | Used | Capacity |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 144 | 36,864 | 22,681 | 1 | 59,546 | 65,536 |
| 158 | 40,448 | 24,887 | 1 | 65,336 | 65,536 |
| 159 | 40,704 | 25,039 | 1 | 65,744 | 65,536 |

The construction fits N=158. The general lower bound excludes 159
even if fractional slack could be reclaimed, so **158 is exact**
for these length requirements. The protocol under test uses N=144,
where it saves exactly one byte per empty data frame relative to
the full two-byte header, never charging more for any nonempty mask.

## Failure scope

A stale frame in the same direction and session always decodes to
its own ordinal. No legal data word begins with the reserved FFFF.
Abandon on truncation, invalid word, unexpected ordinal or missing
terminal. Under trusted per-link causality the [two-sided
confirmation invariant](../direct_flight_fused/PROOF.md) is unchanged.
This does not address reuse of stale context across sessions,
network trust, independent payout evidence, or a changed local table.
An independent length field, fewer legal masks or a weaker ordering
claim would change the bound. A 576-barrier schedule cannot adopt
these same length promises merely by declaring a shorter clock.
