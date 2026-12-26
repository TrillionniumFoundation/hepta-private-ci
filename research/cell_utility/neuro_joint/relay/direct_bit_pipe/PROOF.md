# Framed causal replay on three local streams

Each run creates one AF_UNIX socket pair per teacher, starts three
children and closes every unused end. The parent is the dispatcher.
Each teacher reads the selected public simulated trial already loaded
in the shared fixture. This processes archived records. It performs
no actual LLM calls or external disclosure. Forked address spaces
also inherit other fixture records. Separation here is functional,
not an access-control guarantee.

An assignment is a big-endian two-byte code
2*(3*ordinal+teacher)+subscription. The observed ordinals are below
152, so this code has high bit zero. A two-byte request for a
previously returned bit is 16384+3*ordinal+teacher. Readiness is
3*ordinal+teacher and a reply is twice that plus the response bit.
These two-byte data records use their own stream direction and
mode. Every outstanding query expects exactly one two-byte answer.
No response with a different teacher or ordinal can be used for it.

Before each nonstatic dispatch, or in the synchronized static arm,
the dispatcher sends each worker one tick byte. The worker emits
zero or more data frames and a single 255 end marker. The final
drain tick sends any remaining late responses. The marker cannot
be the first byte of a data frame. Fragmented reads are assembled
until complete. Incomplete reads raise an error. Partial runs do
not enter the result. A simulated forever-missing response is
withheld at the sender, and attempted but unsent frames are listed
separately. This is not a transport loss recovery test.

There are six clock and completion-marker bytes per dispatch, plus
six for the final drain. Every teacher sends one startup byte,
receives one shutdown byte, and sends a final completion marker and
eight CPU-time bytes. Thus the control total is 33+6(N+1). The
unsynchronized static arm needs 33 and no clock exchange. Timing
includes socket creation, process initialization, replay and teardown.
The worker interval ends before its final status send. Parent and
worker CPU are reported separately. Clock metadata and task records
are preloaded and the synchronization messages charge only the
running exchange. Key transmission is priced separately when a
32-byte reference would need to be supplied for each distinct task.

The known-schedule buyer computes release availability from the same
external fixture. The explicit buyer uses two-byte readiness frames.
Both choose queries from current score intervals with the deterministic
issuance-order tiebreak in the previous study. A decision is required
to match the prior action root. Active queries must match their prior
ordered query root. In the subscription-aware modes, the fifth
override itself needs no return. Live query time advances the actual
stopwatch but not the fixture clock. No real-time latency result
outside this local simulation follows.
