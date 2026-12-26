# The empty-price message need not cost a byte

The negotiated 144-round [rank-bucket data code](../direct_flight_bucket/PROOF.md)
consumes first bytes 0–143 for empty support masks. The largest
valid two-byte prefix of a nonempty mask is 59,544. Hence every
data frame starts with a value less than 233. The separately
reserved terminal starts with 255. Prices may be attached only
to an existing support message in an agreed synchronous session.
Use no marker if the price set is empty. Otherwise use these
previously unused first bytes, followed by an unchanged support
message bearing its full ordinal.

| First byte | Meaning | Further price bytes |
| ---: | --- | --- |
| 233 or 234 | One slot, high bit 0 or 1 | 1 low slot byte and 4 price bytes |
| 235 | Two pairs | 11 |
| 236 | Three pairs | 16 |
| 237 | Four to 384 pairs | 2 count bytes then ceil(41n / 8) |
| 238 through 254 | Reserved | Reject |

A slot is in 0..383, and a price is in 0..2^32−2. Concatenate
sorted pairs of 9 slot bits and 32 price bits, with any unused
leading bits set to zero. Reject ties and out-of-order slots,
invalid prices, padding, missing or extra data, noncanonical
counts and reserved markers. The paired body is received entirely
before entering the common support and price state. A legal price
block cannot impersonate an ordinary support prefix or terminal.
Do not infer whether there were hints from elapsed time.

One hint costs 6 bytes, two cost 12 and three cost 17. For n ≥ 4,

    3 + ceil(41 n / 8) ≤ 6 n,

since 7n ≥ 24 and 6n−3 is integral. The largest block costs
1,971 bytes including marker and count. Under a fixed support body
and a separate byte-aligned prefix for the hints, the worst-case
single-hint length cannot be five bytes. There are
384 × (2^32−1) > 256^5 distinct single-hint values. The six-byte
worst case is sharp within this restriction. This argument gives
no lower bound for codes jointly reassigning support and price
values or using a narrower service price distribution.

There are 11 useful price boundaries per date, 12 dates, seven
remote links and two directions. At each such message the previous
counted protocol paid at least one byte beyond 6n. Total savings
must therefore be at least 1,848 bytes. The final daily support
frame never carries prices even if otherwise valuable. At the
next date clear every public and private price. A malformed or
stale supporting frame applies neither update. The price hints
do not grant evidence about unobserved transfers, restore missed
cross-endpoint joins, or change the underlying time model.
