# Local progress memory and a separately priced remote model

At elapsed count i and score S, H is chosen when
15S+30 < 19(i+1). A rare receipt adds four, a common H receipt
adds one and a common W receipt adds zero. A mismatch terminates with
rejection, overriding acceptance on the last round. Every passing
prefix can occur under the reference because both passing symbols
have positive probability every time. The caller owns the current
table, the local log classifier and the first W action.

## Distinguishable states

Work within one preinstalled horizon. Merge all successful terminal
states. Going backwards, assign the same label exactly to states with
the same current choice, common successor label and rare successor
label. Every mismatch has the same terminal outcome. Equal signatures
give identical future outputs by induction. A different choice
distinguishes immediately. A different child label is distinguished
by its symbol followed by a distinguishing suffix. This proves
minimality within one elapsed layer. The system outputs choices or
terminal decisions, and does not expose its internal numeric score.

An external nonwrapping ordinal permits reuse of labels in different
layers. Count the largest active layer plus the retained reject
state, with acceptance inferred at the end for all passing states.
If progress is internal, two active states in different layers
differ on an all-common suffix because one reaches the accept state
earlier. The minimum is then the sum of active widths plus two
absorbing states. These numbers describe a deterministic machine with
this fixed policy and horizon. Installing a layer-dependent decoder,
the underlying table reader or the log classifier requires more space.
The tested kernels use explicit fields, without installing a quotient
lookup table.

## Three-byte step

The low bytes of S and i go first. The high byte holds the high three
bits of S, the high bit of i, the horizon flag (201 or 309), and a
tag times 32. Input tags 0, 1 and 2 denote common, rare and mismatch.
Output tags 0, 1, 2 and 3 denote W, H, reject and accept. Shape errors
return 100. Invalid tags, i outside the active horizon or S>4i return
101 with no write. The caller must supply a reachable ordered history
and stop after terminal status. Shape checks cannot tell whether a
well-formed state is reachable or whether an answer has been repeated.
The largest reachable S is 1236. All computed comparison products fit
32 bits even for malformed fields, and guards precede all writes.
The cap of three bytes is an implementation choice, not a universal
wire lower bound.

For IPC a freshly forked worker inherits the linked code and one
stream endpoint. It sends one ready byte. Each update costs three
request and three response bytes, then a done byte and a final
acknowledgment close the session. These three control bytes are
charged, without extra control round fees or operating system frame
charges. The completed design therefore costs at least 7N+3 units
including N extra blocking updates. We also compare with one byte or
one round for the whole contract and with single-unit synchronization
per step. Any implementation that incurs two new units already
exceeds the observed shared margin if that margin is below 10
milli-successes. Local state can be kept without any such messages.

Timing the whole transition corpus in one C loop measures single-step
calls excluding Python traversal. Each input and output slice is three
bytes, one indirect call per row. All outputs are compared. The null
kernel returns a shape status. The separate paired subprocess test
uses every fifth log as rare, starting with the first, and actually
feeds the previous frame into the next request. This workload is for
cost only. It is not sampled from a model or counted as evidence.
Wall and parent process CPU are in nanoseconds. Child CPU is the
difference in resource use of reaped child processes. Compiler and
linker costs are outside the runtime loop. No rate for actual CPU
use or physical transport is assumed.
