# Local evidence, dates and reply cost

An uploader retains its own legs only. The historic index is by
directed airport pair and dated observations. For a first leg ending
at t, a complementary candidate departs at or after t+2700. For a
second leg departing at t, it arrives by t−2700. In each case check
the observed profile capacity and the party price of the opposite
leg. Keep the current half only if some prior observation completes
it strictly below the sender's current observed high. The rotated
airport control alters only the screening lookup. Current quotes
always require the true airport, time, profile and price.

At the end of a date the cell may retain observations for screening,
but all live quotations, root evidence and forwarding associations
expire. A failure of temporal stationarity can cost communication
or suppress an opportunity. It cannot directly produce a successful
sale. Every reported live completion either has two actual local
legs, or consists of two valid parts from different cells of the
same date. A forwarded part is offered only at a public boundary.
Its recipient can respond no earlier than the following boundary,
and a buyer can consume the response only after that boundary. The
last publication cannot relay a new request in useful time.

One seed per slot and date at the root gives each collaborative
reply a unique antecedent. The root remembers who supplied this
slot and the exact half. The other endpoints need the half but no
extra owner identity. The owner is excluded from the forward and
can supply an ordinary complete price if it gains a complement.
All parties assume the same agreed schema, calendar and reliable
in-order support stream. A receiver can use a seed throughout its
date. An optional upload header uses three bytes when a new
partial record or a collaborative answer is present. Under this
direction-specific grammar a high bit in an otherwise impossible
complete-count extension signals a one-bit presence flag and a
nine-bit answer count. Each partial costs eight more bytes. Replies
use two bytes each for slot and price. Standard complete price and
support encoding follow. Each nonempty downstream batch of seeds
costs three plus eight per record. Current prices must fit 16 bits.

Ignoring compression and congestion, forwarding a nonroot seller's
new seed requires at least 48 payload bytes to six other nonroot
peers and 56 for a seed from the root. Even when several slots share
a header those payloads do not disappear. A subsequent successful
reply adds at least four uplink bytes before any final price
updates, grants or results. In comparisons retain all costs, including
repeated independent uploads and forwarding that nobody ever uses.
A positive total still need not improve on the cheaper complete-only
baseline. There is no assumption of free real-world broadcast.
