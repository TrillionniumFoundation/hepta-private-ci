# What did the chooser know at a common deadline?

The original task-by-trial replay is retained exactly. The comparison
in this extension is retrospective. It assumes the archive clocks
can be placed on a common timeline. Those timestamps need not describe
a synchronized service, and obtaining alternative teachers' future
start times is not a proposed live procedure.

Let T be the earliest recorded start among the three fourth trials
for one held-out task. An earlier chosen teacher's binary result can
enter the deadline posterior only when its matching end time is at
most T. Calls started but unfinished are marked pending. Later calls
are reported independently. An end exactly at T is available.
Arithmetic comparisons use the archive's ISO timestamps. The program
checks missing, reversed and incomparable intervals and reports
timestamps with no timezone annotation. The archive includes
historical conditions that can make all three reports unavailable.

## Separate sources of information

The fixed case keeps the training leader and order from the earlier
study. Only feedback is delayed here. This is not an assertion that
all training trials were already complete. Nominal starts use counts
from training trials completed by the earliest start among the three
first opportunities. Add one success and one failure to each teacher
before dividing, including if there were no such reports. Rank by
that mean and the predetermined teacher order. Keep those initial
assignments fixed. For the fourth action recompute training rates
using the same smoothing and only training trials completed by T.
Then combine each on-time bit with that rate as in the earlier study.
Keep the unmodified rate when feedback is missing.

A metadata-only timing check found an initial order inversion in one
airline task. The nominal training deadline can occur after a stored
fourth trial began. It remains an expressly marked infeasible
diagnostic. The early case sets the initial cutoff at the earliest
recorded start of any of the twelve alternatives for this task, so
the initial ranking itself cannot read later completion labels.
Also report results omitting any task where the earliest first-trial
start is later than some alternative start. Even with these changes,
the selected first three calls may overlap or start after T. This
study permits preassignment and still charges all associated calls.
It does not claim that four user requests were actually serialized.

Each case includes a constant initial leader, an identical first
three calls followed by the highest applicable prior without new
feedback, and the responsive action. All net changes are relative to
the frozen domain leader in the previous experiment. For chronological
arms this is a historical reference that can itself contain later
information. Also compare with their own prefix-only controls by
subtracting scores under identical ranking and training dates.

## Late reports and dropped observations

Fix the selected order and observed on-time bits. For every missing
bit enumerate both possible outcomes without reading its actual
value. The set of possible final teachers is exact because each
completion of the missing binary vector is examined. Before scoring,
this yields counts of potential and inevitable changes without using
any fourth outcome. At the scoring stage only, bound rewards between
the least and greatest recorded fourth outcome among these teachers,
then sum over tasks. These bounds allow independent hypothetical
completion choices. They cannot establish an effect of actually
waiting, and differ from the observed deadline rule that leaves
unreported teachers at the prior. Separately remove each visible bit
one at a time, count changes and score each removal on the same
fourth archive entries. These removals are correlated within tasks
and are not additional data.

Training reward extraction uses a chronological event list. Each
lookup reads only counts in a prefix of that list. Diagnostic counts
at the fourth cutoff include the number of already completed training
trials for each teacher, collapsed over held-out tasks. Counts across
different held-out tasks generally refer to overlapping records.
The selected schedules and all sets of possible and dropped-action
choices are frozen before fourth scoring. Hold out the same keys and
reuse task-level resampling, fees, and archived reward definitions.
No real user, business action, permission or payment is involved.
