# Keeping the exact patch alphabet with on-demand reference rows

Every endpoint knows the same sorted table names and sorted original
row identifiers. A lazy lookup serializes the original typed row
with the same sorted finite JSON used by the full index, then parses
that row. The pinned table models contain independently serialized
records and no parent-level transformation. The loaded values
therefore equal the original index entries. A new row uses its
literal key and never reads an index value. Decoding a change copies
every modified path without mutating the cached value. Cache eviction
can change computation and memory but not future byte output. Verify
this explicitly by comparing with eager packet bytes at every request
in each of three complete passes, and checking the reconstructed
canonical output and the original database after all passes.

For a sequence of lookups and capacity C, the final least-recently-used
order is the last C distinct referenced keys, oldest first, when
at least C keys occur. Otherwise an initially empty cache holds
all distinct encountered keys in last-reference order. Repeating
the identical sequence preserves either final order. The unlimited
case is the second case and the uncached case has no entries. Thus
after one pass, the next pass's hit and miss sequence repeats on
each exact repetition. The run verifies end order at passes one,
two and three and verifies hit and miss counts at two and three.
This is a conditional extrapolation to the same trace, never a
prediction about the next unrelated task or user.

The three senders and receiver share a single immutable typed public
database in memory but each gets its own index instance. Four-index
setup is timed directly. Stored bytes count the sum of each retained
record's sorted default-space JSON representation, excluding interpreter
and map overhead, source database and the four sets of sorted keys.
Capacity counts are in rows and imply no fixed bound on serialized
bytes for arbitrary future domains. Report live entries and peak
retained entries. A record being decoded can be an additional
temporary object. Cold transfer still includes the entire initial
public database when the receiver lacks it. Missing preinstallation
with the same domain profile falls back to raw as in direct_compose_patch.
A mismatched profile refuses the transaction.

Run five rotations, all modes once per rotation, ordering the start
mode cyclically. Each pass times a fresh outgoing copy plus decode
and local byte validation. Keep the same control and frame sizes as
direct_compose_patch. For N repetitions estimate the per-rotation
CPU total as measured setup plus first pass plus (N−1) times the
second. A cold receiver adds the measured adapter and database
load from that rotation for patch modes. Summarize the median of
these paired estimates. Compare the extra CPU and bytes against
zlib in the same campaign. A positive saved byte count and extra
CPU T imply a transfer rate ceiling of saved bytes divided by T.
Cases with no byte saving are flagged separately. The estimates
exclude fit, candidate execution, operating system setup and real
network contention.
