# Why two counts suffice in this fixed common-delay experiment

The source has one fixed preloaded task order, one fixed terminal bit
and completion timestamp per potential assignment, an exact global
warm prior, and deterministic upper-first polling followed by a fixed
proposal. The only uncertainty across worlds is a common added lag
or permanent loss. The source sends no terminal-drain information.
A causal summary is restricted to information already visible to
the source dispatcher. It does not contain worker internals, future
outcomes, actual completion timestamps, a direct latency measurement
or an extra observation during a response round.

## Prefix identification

Take two worlds whose reported poll counts and returned-position counts
agree at every source release through j. At the beginning of each
release assume inductively that all previously observed replies,
decisions, queues and charges agree. The spending guard is then the
same. If polling is needed, the ordered list of unpolled peers is fixed
by their upper endpoints and tie priorities. Reading an answer can
end the sequence early but cannot change the relative priority of any
remaining pair. Equal poll counts therefore query exactly the same
teachers at this release.

Order the two worlds by lag with permanent loss last. For each polled
teacher, the pending positions that are ready in the later world
are a subset of those ready in the earlier world. All positions have
a fixed completion timestamp and the outstanding lists agree.
Equality of the total returned counts over the queried teachers forces
each nested pair to be equal. The outcomes of those positions are
fixed, so the literal responses and costs agree, as do the chosen
assignment, subscription and next public state. The argument starts
from the identical empty prefix. Induction proves the two count fields
identify the entire observation history, including empty and stopped
releases. No chronological assumption about which pending position
finishes first is needed.

Consequently a receiver supplied with the full count prefix can
replicate any deterministic one-way summary of these observations over
the same scheduled releases with the same or greater delivery latency.
The earlier full-prefix value already upper-bounds that entire class.
The optimizer is allowed to know this campaign's correspondence
retrospectively. The claim does not say an unfamiliar receiver can infer
hidden labels in live data. Changing even one terminal bit can give
two replies with identical counts but opposite content. The tests
include that counterexample. Nor does this bound cover new worker-side
information or unscheduled faster probes.

## A paid fixed slot

Choose a source ordinal before the session. Send one byte unconditionally,
using the top two bits for poll count and low six for return count, or
restrict to just one count. A zero byte is still charged. Receipt is
available only after the source release plus the stipulated delivery
lag, strictly before a later receiver release. The position is fixed
throughout all delay worlds. Searching positions on the evaluation
worlds is an optimistic diagnostic. The first ordinal cannot reveal
anything because the source starts without pending tickets.

The one-byte projection cannot outperform the complete count history.
A receiver may also ignore the byte. When these two bounds coincide,
the single-slot optimum is exactly determined. Otherwise compute the
full observation-tree hull using the single byte. The conditional
pre-existing connection case charges one byte and no added round.
The fresh case charges the same one byte plus four session-control
bytes and two control rounds. A separately enabled source must include
its own incremental utility and bills as in the previous study. There
is no absence-as-data channel and no loss recovery for a missing slot.
An unavailable side channel can use the no-edge rule, but an attempted
frame still needs accounting.

## Maximum bill worth paying

Let E(p) and L(p) be weighted receiver values with and without a free
observation, W the total world weight and p the nonnegative common
price per metered unit. For p>0, the largest strictly profitable
constant bill is bounded by the supremum of

    (E(p)−L(p))/(Wp).

On each linear interval this ratio has the form a/p+b and is monotone
or constant. If the free intercepts differ the supremum is infinite.
Otherwise inspect every positive slope breakpoint of either hull.
On the segment before the first positive breakpoint the ratio is
constant. Beyond the last it is zero, since the original immediate
fallback is available. A positive supremum gives the break-even
bill, with strict profit requiring a smaller bill. Price intervals for
each tested bill come from the exact intersection routine of the
previous study. Fresh-session and pre-existing paths remain distinct.
