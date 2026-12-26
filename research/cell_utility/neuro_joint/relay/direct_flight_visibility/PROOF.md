# What a visible witness certifies

Restrict proposals to complete two-leg routes assembled from the
paid responses on one date in a fixed, immutable public simulator.
A projected leg keeps the airports, exact departure and arrival,
three seat bits and cabin prices. A join requires the same profile
bit, two usable legs on that date, three distinct airports and a
connection of at least 2,700 seconds. Under these rules a strict
fare drop from any joined route certifies that an independent
transfer search has a lower result. The selected search must
actually return the improved fare. A bare witness never counts as
a delivered improvement. In a changing service this argument would
need refreshed availability and validity semantics.

At a direct quote the sets in increasing inclusion order are the
cell's own prior observations, the same plus the last synchronized
union, all prior rounds on any cell, all rounds in the day, and
all feasible inventory. Each minimum price is nonincreasing along
this chain. For each confirmed lower transfer, find the smallest
view with a witness. The resulting categories are disjoint and
exhaustive. A failure of the day view does not prohibit guessing,
a different search plan or a different identifier. These are
bounds for the stated observation and witness rule only.

Incoming leg sets are updated after the simultaneous batch. At
each nonfinal fourth round the root holds the last union, adds its
own new observations and receives from each peer exactly its local
difference from that union. This recovers the next union. Returning
the difference between the union and each peer's current knowledge
closes the induction. Every directional payload includes a two-byte
count. Each leg has a 19-byte representation. These are application
bytes attached to the base exchange, without a standalone transport
or acknowledgement claim. Counters are still charged at zero new
records. The last boundary cannot benefit an action in the same
day and the fare cache expires then.

With observed witnesses independent of the additional check and
each actual search strictly improving, the best possible capped
choice has exactly one improvement per cell-day with a witness.
The first witness attains it without lookahead. This is not
necessarily optimal for sweep or waiting costs. Let the difference
of two views in the number of issued checks, serialized bytes,
extra scans and newly waiting rounds be c, b, s and r. Their gain
difference is exactly

    (1 − p)c − wb − xs − tr

at per-call, per-byte, per-sweep and per-wait costs p,w,x,t. In
particular if sharing consumes extra bytes and supplies no more
checks, it cannot win for any positive w when x=t=0 and p<1.
Current-day evidence cannot be reused across days to defray b.
