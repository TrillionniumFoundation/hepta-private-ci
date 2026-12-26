# Exact stopping on an observation tree

## Information and decisions

For each delay piece replay the same full upper-first policy as in
direct_poll_stop. Its command and response prefix remains unchanged
until permanent retirement. At each dispatch the hard guard, if
enabled, acts before the first poll. Otherwise a controller can retire
to o4 immediately before each poll or before assigning a teacher. It
can also issue the current proposal as its last active ticket,
suppressing the subscription known to have no future use. The only
continuation commits the original policy's next operation.

Build the tree of these public prefixes. The pending positions are
ordered by issue time on each teacher stream. Each poll branches only
on the literal encoded count and colex bytes for the returned positions
and labels. The queried teacher and event ordinal are already determined
by the prefix. A committed assignment without a poll adds no new
information. Pending counts, known scores and previous commands are
recoverable from this history. The implementation rejects inconsistent
next operations for a shared prefix. No absolute lag, event completion
time, readiness flag from an unqueried teacher or terminal score is an
input to the witness. Distinct policies that have already retired do
not return to this tree.

## Terminal charges and optimization

For each legal terminal alternative record the gain of its assignment
prefix followed by o4 forever, relative to o4 from the start. Count
task switches from o4 and charge 100 milli-success units apiece. This
gain is the same for all worlds at a public node for that alternative.
Price each poll and each extra wire byte, including the final drain,
even after retirement. Finite lags eventually yield all outstanding
labels while permanent loss yields only the empty response marker.
Those costs can differ between worlds with identical observed replies.
The tree cannot branch on the later cost. Both alternatives at an
assignment node pay the same outstanding bill because the final ticket
opens no subscription.

Let a node carry worlds of nonnegative weights w, a common terminal
gain v and world-dependent charge counts q. At unit price p, stopping
is feasible under loss cap D exactly when v−p max(q) is at least −D,
including worlds of weight zero. Its unnormalized value is

    v sum(w) − p sum(w q).

Keep the largest feasible terminal value or the sum of the best values
of all response children, whichever is greater. A continuation with
an infeasible child is forbidden even when that child has zero mass.
Induction over the remaining operations proves optimality because
children are disjoint public observations. Randomizing between feasible
pure policies cannot improve this linear objective with a hard
per-realization loss guarantee. The same claim would not automatically
hold for an expected-loss constraint. Resolve ties in favor of stopping,
then committing a last ticket, before continuing. Replay the chosen tree
on each world and recheck the individual and weighted charges.

## Bounds and chronology

On any single realized world, a controller retiring after m committed
proposals produces the same result as an announced cutoff m. An
announced stop can omit the last subscription and every later query.
It pays no more. Indeed a finite drain for n positions costs two plus
ceil(n/8) bytes. Splitting it into k returned now and n−k later cannot
reduce that cost because the immediate colex payload contains at least
k label bits. Removing a subscription cannot enlarge the drain.
The permanent-loss analogue follows from the empty count marker. All
queries have nonnegative additional round costs. The same guard was
checked before the last committed ticket in either case. Therefore the
oracle allowed to change the announced cutoff separately for each lag
attains the unrestricted hindsight ceiling. Check this equality against
every possible immediate stop and final ticket in every world.

A single best fixed cutoff fitted to all the evaluation worlds can be
realized by an observation-constrained tree. With no extra loss cap,
the training-fitted fixed cutoff is no better in this objective than
that fitted fixed rule, which is bounded above by the best causal tree,
which in turn is bounded by the per-lag hindsight ceiling. A perfect
training match would not imply generalization. The tree's decisions
respect when information arrives, but its optimization sees the entire
held reward tables offline.

The five point masses and continuous lengths are separate hypothetical
measures on the same administrative calendar. The finite clock sweep
from the preceding study ensures that every observed answer and stop
bill is constant on each covered lag piece. Modeling common delay
in this way supplies no estimate of an actual network distribution.
