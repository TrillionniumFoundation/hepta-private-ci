# What a graph assembled from training responses can certify

For each projected leg store the origin, destination, date, seconds
on the local EST clock, cabin prices and the profile validity mask.
No constraint in this task depends on the flight identifier once
the price and eligibility are known. Deduplicating identical projected
legs preserves the minima. For each directed pair, date and profile
take a minimum of direct leg costs, then a minimum over compatible
pairs of retained legs with distinct endpoints. The latter is a
min-plus product with a layover predicate and a shared date/profile.
A retained price is the cost of a feasible witness, so it is an upper
bound on the true minimum of its type. Missing witnesses are unknown.
Two retained minima can still be in the wrong order when one route
type is incompletely observed. A witness can use legs first seen in
different contributors.

Training searches cover both directions of every training pair on
every date and profile. Any projected training-pair leg in a transfer
response must therefore also have appeared in a direct response at that
date, given the same unchanged inventory. Thus E=D. A held endpoint
pair has no direct witness in either E or D. Taking transfer when no
known route exists hence makes both of their transfer-fallback rules
identical to always transfer. With direct fallback those graphs predict
transfer exactly when a composable witness exists.

For full A and transfer fallback, the direct-support bitmap and the
cheaper-witness rule disagree exactly where both witnesses exist and
the transfer witness costs strictly less. Any gain over the bitmap
must come from this set. This gives a direct falsification check for
claimed gains due to the min-plus operation.

## Fixed serialization

Use network byte order and a fixed catalog of codes, dates, profiles,
split, inventory identifier and ordering shared by all peers. A graph
edge takes 20 bytes. Source, destination and date take one byte each,
two EST times and two unit fares use four bytes each, and the profile
mask takes one byte. A bit table for all ordered distinct endpoints
uses ceil(20 × 19 × 3 × 3 / 8) = 428 bytes with four zero padding bits.
The 47-byte header contains four format bytes, kind, source, target,
the 32-byte schedule digest and four-byte count and payload length.
Each 39-byte acknowledgment names a format, kind, source, target and
the digest of the accepted message. It is a local consistency check
only. Seven uploads and seven broadcasts cost 14 × 86 bytes in
overhead in addition to the payloads. The root's own graph costs
memory and no link bytes.

For the bitmap-only rule an edge is observed somewhere exactly when
the OR across contributors contains the bit, so each contributor can
discard all schedule and fare fields before transmission. Receivers
need only a broadcast table for their real-time decisions. A full
graph and a bitmap give different scalar storage costs even if these
decisions coincide. Report the amortized cost over the fixed requests
without pretending the shared catalog, live transport, authorization
or provenance would be free on a production network.
