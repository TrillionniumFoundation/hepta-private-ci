# When exact state disclosure matters

Fix the trained candidate order or the trained first-metadata table.
At a given activated prefix let P contain all equivalence relations on
those candidates that respect their observed row counts and any
already disclosed lengths or pair equalities. Empty states are all
equal. Different row counts or different exact lengths imply different
states. Equal lengths alone never imply equality. For each relation
in P, the previously frozen completion controller returns one observable
action, either continue or stop with a specific activated index.
A hypothetical relation is supplied only for pairs whose two members
are already active. Length facts about activated senders may eliminate
relations inside P. They do not make any assertion about a future
sender. This restriction preserves the earlier activation policy.

If all actions agree, the actual relation belongs to P, so taking that
common action is lossless. Conversely, if actions differ there is no
single action that preserves the earlier policy on all those abstract
relations. Additional information distinguishing at least the two
different outcomes is necessary. This is an observation-model bound.
A real database constraint may eliminate abstract possibilities.

For two positive-row senders suppose equality would lead to a different
action than inequality. With no prior disclosed delta, seeing one
value leaves open whether the other matches it, as long as both
matching and alternative values of that length are admissible.
Thus a deterministic protocol limited to full-value requests and
equality outcomes needs both values in this branch. For three active
candidates and no prior values, any informative pair costs two queries.
If each answer to one pair determines the action, the minimax number
is two. Otherwise every possible first pair leaves an ambiguous branch
requiring the third value and three suffice. The pair selector compares
both possible equality outcomes and takes an informative pair with
minimum worst remaining count, resolving ties in training order.
This proof treats equality only as the response. If the supplied
values also reveal distinguishing lengths, the implementation may
stop sooner. It does not assert globally optimal bytes.

For example, with three equal positive row counts and payload lengths
two, the states (ab, cd, cd) and (ab, cd, ab) have identical counts
and lengths but different majority winners. In contrast, three
different positive lengths force all distinct states. The state
equivalence can then be known without any full deltas. The test suite
checks equality of the entire activated sequence and winner on
125 concrete triples, six query orders, three target policies and
three demand modes. It includes errors, empty states, compressed count
buckets and different data of equal length.

Every activation costs a dispatch byte, three metadata bytes and
a final one-byte decision. Each request for a separate length costs
one byte plus four response bytes. An attached length costs four bytes
only on nonempty states. A full-state request always costs a query
byte and the canonical sparse delta. It additionally costs four bytes
if the length was not already sent. With an equal activation count,
savings are exactly the reduction in delta and query bytes minus any
extra length exchange. Counts of sequential request rounds assume
all requests for the same stage in parallel and omit the final one-way
decision. There is no wall-time inference. The compact adaptive table
is charged once in the 1, 10 and 100 replay scenarios. Model fitting,
generic code and fixed order are preinstalled in all methods.
