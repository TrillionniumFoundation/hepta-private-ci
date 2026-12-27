# Measure whether compact command blocks justify their complexity

Hold the entire 32-request dispatch and clock design from
direct_compose_wave fixed, including all receipts and decision commands.
Keep TCP loopback, both raw and zlib independent replies, no cache,
and each sender's separate process. Compare the original indexed block
against two smaller encodings in the same workers. Use one initial
pass for each of the six configurations and then five cyclic repetitions.
Record elapsed, CPU, send count, input/output bytes, latency including
ordered backlog release, startup, shutdown and synchronization as before.
Check each request event and answer against the original synchronous
oracle, and count all transferred bytes independently on both ends.
Group numbers still range from 0 to 239. Empty local command lists emit
no bytes, and a batch may end without any activated slot on that stream.

Variant one keeps a count byte per nonempty block. A free bit marks
a new context at the start of a block when no group remains active on
this sender. Its first command is necessarily a new activation, so
its byte is a global index. The aligned window follows. Each remaining
byte gives a six-way command and position 0 to 31. Expect exactly H
additional bytes versus serial for H nonempty command blocks.

Variant two infers the non-decision operation from the context phase.
Use five position bits, two operation bits and one block-terminal flag.
The first activation with no open contexts instead carries an offset
from the most recent aligned window, with an escape for large gaps and
a reserved end-of-batch code. Preserve multiple commands for a finished
group, in particular the acknowledgment before final selection.
Give the exact gap rule, worst-case bound and a synthetic counterexample
to dropping all escapes. The reliable ordered stream assumption is
essential. No arbitrary replay or corruption detection claim.

Compare measured command savings with total batch cost, including
sender and coordinator CPU, and derive the conditional break-even
byte rate for a positive CPU penalty under an additive serial transport
model. Report no net advantage where appropriate. No additional label
inspection, no change to the simulator, no external archive transfer.
Run synthetic checks for gaps, boundaries, idle senders, pending
receipts, repeated contexts, invalid window positions and fragmented
messages before running published fixtures.
