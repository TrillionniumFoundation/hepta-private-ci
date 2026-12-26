# Direct inversion at the two common counts

Let the public sorted keys in a window be K and their local inverse
table be I. For one price with ordinal i, encode exactly the same
5+12 or 5+16 bits as the previous window code. The decoder can
index K by i directly. For two prices with i < j the previous
subset rank is

    r = i + j(j-1)/2.

For fixed j the ranks fill the interval from j(j−1)/2 through
j(j+1)/2−1. These intervals are consecutive and disjoint up
to rank 495. The unique second ordinal is therefore

    j = floor((1+sqrt(1+8r))/2).

Integer square root suffices because replacing a nonnegative
argument's square root by its floor does not change the outer
floor. Subtract j(j−1)/2 to recover i. Reject rank 496 and
higher, including any high padding. Wide amounts require at
least one price that cannot be represented in the compact
domain. A compact price times any agreed party count fits the
original 16 bits. A partial prefix delegates to the established
parser, as do more than two prices. The general byte format is
unchanged.

## Measuring the cost

A complete deployment has 132 eligible publication windows.
For each window build eight distinct sorted tuples and eight
inverse dictionaries, one for each endpoint. Use the sending
endpoint's copy for encoding, the receiver's for decoding.
The table size is a shallow sum of object, tuple and dictionary
storage. The integer objects for keys and small ordinals are
reused. Exclude the already agreed task calendar. Serialized
operation needs one live table at each endpoint. The replay
keeps all tables live for reproducibility, as well as a separate
list binding them to timed calls. List binding is a harness
cost reported separately. One set of codec timings assumes
preloading and another adds table preparation with no reuse
from another deployment. No preparation is charged to the old
literal code.

For a diagnostic run an extra table round trip per observed
price, including mixed frames that use the established parser,
alongside a plain loop. This is not subtracted from application
cost. The complete measured methods include all support-only
frames and preserve every previous payment and opportunity.

The timing callback records generation counts and elapsed
process and wall time between cyclic collector start and stop.
This only describes the measured interval. The paired hold
disables cyclic collection during that one encoding and decoding
block, then restores it immediately. An automatic collection
can occur afterward, including in another measured method.
Reference counting remains enabled. The complete experiment
also records a final explicit collection before stopping the
clock. A suppressed-collection measurement is not an estimate
of sustained end-to-end throughput without cleanup.
