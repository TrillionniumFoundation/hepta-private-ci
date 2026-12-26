# Independent shards and static supply

Only positions i, i+8, ..., i+120 of the 128-slot warm support are
nonzero at cell i. Their sixteen three-bit entries can be packed as
a six-byte little-endian integer. A sender rejects any support
outside the assignment. Restoring each shard places its bits at the
same positions and no two shards overlap. The common support is the
bitwise union, equivalently the integer sum. No carry between shards
is possible.

On link i, the return to that cell contains the seven other packed
shards in increasing participant order, skipping i. Including the
cell's retained shard reconstructs exactly the same 384-bit table.
If the old support is B, the incoming differences and the common
support update are functions of B and the same local facts. Equal
initializations therefore imply equal updates at all 144 barriers
for unchanged inputs. Static information can change auxiliary price
routes. It cannot change the fixed primary support tape in this study.

## Information required

For arbitrary independent shards and fixed other inputs, varying one
shard changes the result at the root in 2^48 distinct ways. The
upload per link in this one-shot fixed-length format must convey
at least 48 bits. Given a recipient's own shard, the other shards
can take 2^336 values, so a fixed return requires at least 336 bits.
These are payload bounds holding all other observable metadata and
timing fixed. They do not establish optimality of the headers or the
application protocol.

Adding a binary status independent of the upload requires at least
49 bits of upload information. The revised opening has two agreed
kind codes instead of a single fixed code, carrying that bit within
the already transmitted header. The receiver checks the context,
direction, canonical length and expected kind, and acknowledges
the exact same header and payload. There is no new application write
or header octet. The session format and dedicated ordered streams
are agreed ahead of time. A dense-only receiver cannot parse this
new grammar. An obsolete, overlapping or reassigned shard roster
must not use this opening. Neither the receipts nor the status
prove a provider will remain available. Updating eligibility in the
middle of a date requires additional information and a new agreement.

## Charges and experiment

The full opening and closing handshakes cost seven times two times
(47+39) bytes. Each seed and return uses another 47-byte header
and 39-byte receipt. The dense 48+48-byte payload pair becomes
6+42 bytes. Savings are 7 times 48 bytes, regardless of whether a
status is conveyed. Separate status costs two bytes and two writes
on each nonroot link. Integrated status saves exactly the separate
charge, relative to the equally packed silent control.

In each direction and mode run 256 synthetic opening and closing
sessions over seven persistent socket pairs, covering all status
masks, with a new context and handshake on every session. Four
sessions per mode also exchange all 144 support changes and the
terminal receipts. These include all-zero and all-one inputs.
The other 252 sessions measure opening and closing only. The
replay of actual graph fees uses the committed withdrawal ledger
and does not re-run those graphs over new socket pairs. Silence
provides no status. When supplied, the same truthful static bit
gives the same prior rerouting choice. New net is the old declared
net plus 14(1+c) where c is the write surcharge. The 336-byte common
saving must not be added to this difference.
