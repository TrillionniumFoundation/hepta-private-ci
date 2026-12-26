# Charge builds on the wire that needs them

Endpoint identity and the ordered barrier are part of the
existing protocol. At each endpoint define one mutable cache
with last-use barrier t, its immutable public key set and, for
persistent variants, a mapping. On an occupied price field the
sender and recipient each request a table. For barrier t again,
reject a changed key set and otherwise return the same table.
For a later barrier replace the table and key-set reference.
Reject an earlier active lookup. The cache is consulted only
when the complete price grammar is actually needed. It is not
an independent barrier tracker for empty messages.

The marker grammar distinguishes a full price after any optional
partial prefix. If there is no complete price neither endpoint
needs the table. A mixed frame packs the same original partial
prefix and invokes the same direct ordinal routine. Decode the
price, restore the literal field, and reuse the original parser.
For larger than two prices the general subset code may sort
keys internally even when a table is present. That time remains
charged. Decoded fields and exact wire are checked for every
method. On the cold path a table lives only for the computation
that requested it. A tuple-only inverse index uses linear search.
A dictionary adds persistent inverse keys but does not alter rank.

If there are h price-containing frames, then exactly 2h lookups
occur, including both sender and receiver. For a persistent cache
the exact number of constructions equals the number of distinct
(endpoint, active barrier) pairs incident to a price-containing
frame. Every such pair must be built once, and subsequent uses
of the same pair cannot be separated by use of another barrier
because time is ordered. In a star with a single broadcast root,
each active barrier therefore requires one root build and one
build per distinct occupied peer. Reusing the same public calendar
across deployments is disallowed for this accounting.

## Timing scope

The primary timing includes creation of eight cache objects,
all support-only and mixed messages, serialization, parsing,
result list construction, cache misses, hits and replacement.
The harness constructs the public per-link input list before
the timed block. The same ordered stream and dispatch driver
serve every variant. Automatic collection is measured and the
paired hold is conditional, as in the table study. A final
collection is charged to total runtime.

An auxiliary replay times the first price-containing message
in each window and all its later occupied messages. It uses
the uninstrumented cache and includes both encode and decode.
A further replay instruments each individual table access,
including misses, and counts endpoint-specific usage. Omitted
pure and partial-only messages cannot change lookup state.
Reported shallow incremental table memory excludes the
externally required calendar and temporary parser results.
The cache holds at most one mapping per endpoint. A cold
mapping does not persist. None of these in-memory observations
establishes a remote end-to-end latency.
