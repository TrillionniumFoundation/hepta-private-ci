# Which history can change the graph without creating feedback?

## Before selection

A primary-support packet carries the endpoint's provisional mask
XOR the last installed mask. Each bit can change at most once in
that packet. The broker sees the actual mask while processing the
old support exchange. It does not observe every qualifying or rejected
leg this way. Both a gain and a loss of a bit receive one count. For
every nonroot endpoint keep one count for each route and profile
across all prior dates. Summing profiles gives a separate coarser
score. No observation from within the new date changes that date's
policy.

For fixed route a to b and potential intermediate station u, define
A_i as the count for a to u at endpoint i and B_i as the count for
u to b. A missing route contributes zero. For each cyclic shift, sum
A_i B_j + B_i A_j over all u and the seven assigned directed pairs
i to j. Choose the highest score, breaking ties in cyclic order
starting at the old date rotation. The wrong-history alternatives
replace j by its next endpoint for scoring only. A simultaneous
rotation of both histories would leave every score unchanged. The
wrong version can accidentally pair a site's history with itself.
The selected physical shift always avoids sending to oneself.

The aligned pair score is symmetric. Inversion of a cyclic shift
therefore preserves its total score. With seven endpoints every
nonzero shift has a distinct inverse, so aligned minima and maxima
are necessarily tied. Report ties and actual deviations from the
old rotation. A nonzero score says nothing about matching fare or
time constraints.

## Gating and fixed support

For a fixed recipient and slot the chosen shift has exactly one
inverse on that date. The broker records the active owner when
sending the first quote. The receiver needs only the transmitted
slot, endpoint pair, intermediate airport, time and prices to reply.
It need not infer the sender or observe the ranking. A reply is
admitted only for an outstanding assignment. The expression above
uses no participation-dependent data. It follows that the day's
assignment is identical for all auxiliary supplier subsets. Restricting
the full schedule to active senders therefore gives every subset's
schedule, including its wasted queries. The checker compares this
projection for every subset. The previous singleton and pair closure
proof applies unchanged. This argument fails if auxiliary purchases
or replies change the primary support or slot enrollment.

## State and work

Seven times 384 one-byte counts suffice through 144 barriers.
The three-count sum is at most 432. Even with 18 intermediates the
score is at most 2 times 7 times 18 times 432 squared, below 2^26.
A four-byte unsigned total suffices. Current shift choices require
three bits per slot or 144 packed bytes. These are representation
bounds. The Python implementation uses lists and mappings, the
existing active-source table, and extra measurement traces. It
does not claim to fit in those byte counts.

There are six shifts, seven owners and at most 18 intermediates
per slot. The planner considers 384 slots per day or 128 distinct
pooled routes. Identical planning work across counterfactual
subsets is evaluated once per policy and charged separately. A
deployment still needs the entire plan. Decoding the primary mask
is pre-existing work. Only updating the count, constructing the
static route intermediary catalogue, and the actual selection
are included in the extra rank timer. For reproducibility the
harness also re-serializes support and checks each mask before
incrementing counts. No extra protocol payload is sent by this
policy. Changes in downstream price and control traffic count in
the deployment bill.
