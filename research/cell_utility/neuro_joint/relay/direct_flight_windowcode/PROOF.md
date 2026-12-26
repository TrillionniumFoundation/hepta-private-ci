# Window-conditioned complete prices

Before final publication the broker and every endpoint must agree
on the exact set of 32 keys in the next buyer window. Sort the key
IDs increasingly. The ordinal of a key is then in 0 through 31.
The existing agreement on which profile belongs to a key includes
the party size. Prices remain exact integers. The quote set has
at most one price per task key.

## Packet grammar

Retain the seed and reply prefix. Its first byte is at least 237
when present. The support starts below 233. The optional final
price field uses first bytes 233 through 236. This requires
agreement on the new version. In particular 237 is no longer a
multi-price marker.

A single price p with party size s is compact when p is divisible
by s and p/s is less than 4096. The 17-bit integer

    4096 ordinal + p/s

fits into two possible first bytes and two tail bytes. A general
single price uses marker 235 followed by a 24-bit field carrying
the 5-bit ordinal and the original unsigned 16-bit amount. The
decoder rejects unused high bits and unnecessary fallback forms.
A fixed two-byte representation cannot hold all 32 times 4096
compact possibilities even if it had the entire prefix space.

For n in 2 through 32 use marker 236. A five-bit count minus one
and one width flag precede a subset rank and sorted prices. If
all prices are compact, encode the per-passenger values in
12 bits, otherwise use 16 bits for all original amounts. For
zero-based positions x_1 < ... < x_n the rank is

    sum over j = 1 through n of C(x_j, j).

Choosing the largest x whose binomial term does not exceed
the remainder recovers the final position. Pascal's identity
bounds the residual by C(x,n-1), giving a smaller next position.
Iteration recovers every subset of 32 keys. The payload after
the marker uses

    ceil((6 + ceil(log2 C(32,n)) + n times width) / 8)

bytes. Unused bits between header and subset rank must be zero.
Parsing uses fixed order and record count, and re-encoding checks
canonical form. Widths, padding, unsupported ranks and impossible
prices are rejected. For n=32 the rank requires zero bits.
The test compares both branches with every old record count.
The decoder restores the old complete-price prefix to reuse the
existing full decoder, a measurable extra cost.

## Scope

The decoder cannot infer the right calendar. One test replaces
slots 0 through 31 by 3 through 34 and an otherwise valid quote
moves from key 0 to key 3. This is a semantic error despite byte
round-trip equality. Do not use ordinal pricing without establishing
the same ordered context. The simulation checks the full calendar
but charges no separate agreement messages.

Measurement is conditional on the old final broadcast and targeted
paths. Each measured frame includes its support suffix. The
terminal barrier has only the same support and contributes no
incremental payload. The counter checks old prices, eligibility,
addresses, grant masks and control bytes. Extra encode and decode
CPU time is the difference of sums on the two paths. If CPU work
and communication serialize, S saved bytes and T additional
CPU seconds have nominal break-even throughput S/T bytes per
second for positive T. A negative T cannot justify a positive
finite threshold. Parallel overlap, round trips, queueing and the
cost of address information are separate from this calculation.
