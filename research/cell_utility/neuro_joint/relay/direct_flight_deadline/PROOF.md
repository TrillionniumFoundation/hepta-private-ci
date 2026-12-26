# When a task leaves the market

Each public simulation date assigns every one of 384 task keys
to a single endpoint exactly once. A key is an ordered origin,
destination and profile. [Reordering](../direct_flight_period/rollout.py)
permutes endpoints within an eight-query batch. Every four batches
end at one publication. A buyer considers the price established
at the **previous** publication. Sellers compute submissions after
incorporating these four batches. The only opportunity for a key
therefore precedes its own barrier's candidate merge.

## Safe suppression

If a seller has processed the exact task, any later contribution
to that key is too late for the buyer. Suppress the seller's complete
price, independently chosen half and answer on the current and later
barriers. Keep the private repeat marker, including the one-per-
barrier decision. Selecting a replacement could change another
task. Root aggregation may still reissue its own joins of older
seeds under the local-only rule.

With the shared completed set, every party suppresses obsolete
offers. The broker additionally suppresses recombinations for
these slots, keeping their prior prices in storage. With a public
calendar, the broker can also remove a forwarded question when
the key arrives next. The earliest response would be published
at that next barrier, after the last buyer opportunity. Direct
combinations of the seed in the current merge are still needed.

The private filtering order never depends on public prices or
partner availability. All proposal acceptances, previous winning
amounts, active assignments and tie orders affecting an unprocessed
key therefore remain the same by induction. Affected packets may
be shorter or have other fields, but authorization sees the same
winning amount and contributors at each buyer opportunity. This
does not promise identical stale price tables. Nor does it promise
a particular saving. For example an omitted obsolete price from one
sender may leave another sender attempting the same price again.

The independent monitor reads the current slot list and checks
the projected prices and owners before each publication. Only
the broker in the deadline setting sees the next slot list.
An own-only seller gets its own tasks. Every method uses the same
primary support and paid actions. Exactly one paid opportunity
per buyer-day and the fixed root assumptions remain in force.

## Calendar information

This benchmark has a prearranged rule for the slot order. The
role and endpoint permutations are not required. If the scheduler
instead partitions 384 distinct keys arbitrarily into twelve
ordered windows of 32 per date, there are

    N = 384! / (32!)^12

possible calendars. With no side information, any fixed-width
description of the entire day's calendar needs at least
ceil(log2(N)) bits. An index in the enumeration suffices.
Twelve independent days require ceil(log2(N^12)) bits when
jointly coded. Per-day ranks rounded to whole bytes, multiplied
by seven outgoing unicast links, give a different explicit
accounting. Sending a four-bit window number for each key costs
192 bytes per day on each link. None of these counts include
framing, reliability or signaling who supplied the calendar.
The complete-calendar bound is not a lower bound for learning
only a sender's own tasks, sparse membership queries or a shared
deterministic schedule. Random arrivals with repeated keys
invalidate the retirement rule itself.
