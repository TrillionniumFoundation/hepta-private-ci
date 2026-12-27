# One-byte commands under a fixed 32-group schedule

Share all dependencies and the next-request generator with
direct_compose_wave. Each slot sees a subsequence of ordered, aligned
windows, possibly skipping entire windows and seeing a late activation
in an earlier position of the same window. During any command block
all positions refer to the same aligned window even if some contexts
close inside that block. A stream may move to another window only at
the next block, and only when all its contexts are closed. An empty
command list transmits nothing. The terminal barrier after the final
block is mandatory even for a sender that received no commands.

Let D be activations, F state requests, H nonempty command blocks.
There are N=2(D+F) commands including all final decisions and receipts.
Serial needs N outgoing bytes. Indexed needs 2N+H. Counted needs N+H,
and phase coding needs N+E where E is the number of large gaps.

## Counted

A high header bit marks no active contexts on that stream at block
start. The remaining seven bits carry 1 through 64 commands. With
no open contexts the first operation must be activation. Its byte
gives the absolute group number. Set base to that number rounded
down to a multiple of 32. Every other byte identifies one of six
operations (open, query, receipt, or three decisions) and the five-bit
position in the same window. Invalid positions, out-of-order phase
changes and noncanonical markers fail. No notice of a skipped window
or other sender's first activation is needed.

## Phase coding

Remember base even when all contexts close. Initialize it to zero.
At the start of a block with no open contexts, use the lower seven
bits of the first byte for the activation offset from this remembered
base. Offsets 0 through 123 are direct. Value 126 requires a following
absolute group byte with gap at least 124. The gap can never be
negative on legal paths. An escape advances base by at least 96.
Since the maximum base is 224, at most two escapes are possible per
sender. Two suffice and are needed by this code on activations 124
and 220 when each has already closed before the next. In particular,
dropping the extension while retaining only seven offset bits would
alias groups 0 and 128 on first activation. This does not prove a
lower bound for arbitrary stateful codes or a different scheduler.

Every byte except an escape extension carries a block-terminal flag
in its high bit. For non-anchor commands the low five bits locate
the task, and bits 5 and 6 encode the three possible decisions or
a nonterminal action. In the latter case an unseen task opens, one
with live metadata can issue a state query, and one awaiting a
receipt acknowledges its state. A task that has acknowledged must
then receive a decision. Selection is legal immediately after metadata
if no state was requested. The same position can therefore appear
twice in one block when a receipt precedes a decision. Batch barrier
252 in a fresh block with no open contexts has reserved low value 124.
The same byte inside an active block can be a legitimate terminal
selection at position 28. Block count never exceeds 64 commands.
The extension never participates in terminal-flag decoding.

The coordinator checks transitions when encoding the two compact
profiles. The receiver separately validates each decoded transition
and its simulator state. Induction on the synchronized phases gives
the exact ordered command path and the same independently framed
responses. A dropped, repeated or corrupted command could masquerade
as a different legal transition under implicit coding. This requires
the existing reliable in-order transport and honest endpoints. No
claim of correctness under arbitrary faults. The buffered reader
accepts fragmented deliveries and never assumes a full frame is one
network read. The coordinator waits for all completion replies before
starting the next batch.

## Cost interpretation

All profiles use the same buffered read path, independent candidate
overlays and identical causal scheduling. The indexed encoder uses
the earlier direct bytes, with no coordinator-side phase validator
added. All decoders perform the context checks. Compare measured
CPU totals and wall times separately. In a conditional additive
model with no overlap, a saving S bytes and extra aggregate CPU time
T seconds break even at S/T bytes per second for T positive.
A nonpositive penalty does not imply a simultaneous wall-time gain,
especially under contention. Neither the ratio nor localhost timings
predict any external network's latency.
