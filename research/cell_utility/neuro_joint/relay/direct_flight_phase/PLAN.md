# Separating compact data from the live command channel

The [short record](../direct_flight_hintcode/PLAN.md) and
[compact full-price](../direct_flight_farecode/PLAN.md) experiments
charged actual serialized prices and control messages independently.
The earlier [IPC command channel](../direct_flight_ipc/channel.py)
uses first bytes 238 through 255 for events. The two compact price
formats can use these bytes below 255. A literal substitution of their
codecs into that old channel is ambiguous. Reproduce a concrete
collision and repair the framing before any combined stream claim.

Preserve eight application bytes for each request or invitation,
three for an answer, two for its receipt, three for a result and
two for its final receipt. A session fixes the price grammar in
advance. Reserve 255 for controls on the command stream and the two
bytes FFFF for terminal. Use the known buyer link to distinguish
possible seller masks of exactly one or two distinct nonbuyer
providers. Include a refusal. Keep the full event number, slot
and buyer prices. For seller invitations require at least the 16-bit
party price of the live partial-travel protocol. Do not accept a
stale command by wrapping an event ordinal. A buyer command or
seller result must match the expected local phase and identity.

Recover both compact header layouts without a free length delimiter.
Exercise ordinary price and empty support, individual and grouped
halves, grouped replies, compact/escaped prices, wrong ordinals,
truncation, repeated control, refused and pending outcomes. Verify
the complete legal buyer-event-mask domain and all seller-event
orderings with a separate integer range count. Include adjacent
messages, fragmented reads and a local socketpair with the same
forms. This is a protocol correctness check, with no new task
labels, training, payment, ledger security or external traffic.
A later end-to-end trial must still account for system overhead,
actual endpoint visibility, all controls and the end-of-session
marker.
