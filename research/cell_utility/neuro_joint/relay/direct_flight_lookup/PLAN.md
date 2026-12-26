# Ask the scheduler for a buyer only when a price must be corrected

The [full map comparison](../direct_flight_finalize/README.md)
showed large overhead for arbitrary assignment. Keep the public
batch membership and ordering, and give a trusted on-demand
scheduler the actual prearranged endpoint permutations. Only that
scheduler knows them before a lookup. Keep the final broadcast and
known-buyer controls and their three price policies. No provider learns
a future outcome, support change or buyer identity from a grant.

Test one request per nonempty next-window correction set. Use a
compact task index or bitmap, one reply packing three bits per
buyer, and explicit one-byte confirmation. Test a causal gate that
uses the actual number of missing recipients and compulsory supplier
corrections to guarantee lower communication cost before buying a
map. Check the bound at extra write prices 0, 8 and 32. Reconstruct
all billing with the same task stream, candidate prices, independent
seller selection and enrollment. Include all actual request,
response and acknowledgment bytes. Omit a write only if the
corresponding packet is not sent.

Compare with an old-day or wrong-window reply requiring a negative
acknowledgment, a missing reply after the request requiring fallback,
and a syntactically current but wrong buyer. Broadcast when lookup
is missing or expired. Count the missed sales if buyer identity
is wrong despite a valid window. Include malformed-packet and
repetition tests. Keep asynchronous late arrivals outside the agreed
window from installing state. Time waiting, private task disclosure
and trust in the scheduler remain distinct costs.

Use full auxiliary participation in both roles and traversal
orders. Keep the original assignment separate from the 16 reordered
placements. The tests use public synthetic schedules and in-memory
messages with a trusted broker. A delegated lookup service is an
extra assumption. No unicast advantage may be asserted until
all extra fees are included.
