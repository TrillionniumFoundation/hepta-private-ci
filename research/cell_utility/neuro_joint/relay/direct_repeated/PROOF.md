# Identification and implementation

Each teacher file gives four archived trials for each task. The
replay uses zero-based trial order. For teacher i let p_i be its
empirical fraction of successful training trials in that domain.
The training and held-out task digests are disjoint. On a held-out
task the primary procedure calls the three teachers once in
decreasing p_i order, breaking ties by the fixed teacher index.
Only the chosen reward after that trial is revealed. Each of the
four calls counts once regardless of reward. The fourth action
maximizes (p_i+z_i)/2 where z_i is the previous binary reward for i.
When all rates are interior this simply takes the highest-prior
successful teacher, or the prior leader if all failed.

The greedy procedure ranks by (p_i+successes)/(1+calls) before each
turn with the same tie convention. The unkeyed procedure maintains
one such state for a domain, traverses tasks by task digest inside
each of the first three rounds and fixes all fourth choices before
opening any fourth reward. The frozen record includes a digest of
each policy's ordered choices for each held-out domain. It has no
per-task trajectories or identifiers. Every evaluation recomputes
both earlier stages, checking them before opening fourth labels.

The mixture chooses a teacher once per task in proportion to the
three training rates, holds it for all four rounds and averages
exactly over the three draws. The placebo keeps the primary first
three calls but uses independent fair response bits only to choose
the fourth. Average over all eight possible bit patterns. In both
controls reward and recorded costs come from the physically selected
archive entry. These exact expectations do not claim extra teacher
queries. The ignore arm implements the same three exploratory calls
and always returns to the training leader.

Compare expected successes task by task to keeping the training
leader on all four calls. Fourth-call switches count the change from
the third call, not the entire exploratory history. Full costs count
the change from the original leader at the first call as well.
The switch break-even price for positive incremental reward and
positive switches is their ratio. A price of 1/10 is a scenario in
units of successful tasks. Fractional expected rewards and switches
use exact fractions. Where costs are reported, decimal spellings of
the archive numbers are added exactly, with nulls retained if a
component is absent. These amounts are not current API quotes.

A compact illustrative sequential receipt uses one ordinal byte for
the chosen teacher and one byte echoing it with a terminal reward
bit. Ordered calls and a single request in flight are assumptions.
The task identifier can be preinstalled or counted as an extra 32
bytes once or at every turn. Four callbacks then require 8, 40 or
136 bytes. Version agreement, task payloads, full tool I/O, model
hosting, durable registration, code loading and failures are not
measured. A locally fixed alternative might dispense with remote
routing messages. A switching tariff should not be added again as
an unexamined communications fee.

A full task is one bootstrap cluster. For the union, draw tasks with
replacement separately within each domain at the original sample
sizes and keep the total denominator fixed. The bootstrap estimates
descriptive sensitivity of the recorded paired differences. It
does not model a fresh training run, temporal dependence of the
unkeyed learner, unknown task overlap or a selected policy's
intervention on later requests. The nominal 95% order statistics
are not adjusted significance tests.

After route freezing, compare each teacher's six trial pairs per
task, and each teacher pair at matched trial indices. Check counts
of common seeds, exact first user text, visible user sequence, tool
name batches, calls with argument values, assistant outputs and
complete visible paths. Omit user-initiated tools and their returns.
Ignore call ids, cost and clocks in text comparisons. Report successful
pair counts only if both rewards equal one, separately from all
pairs. Verify configuration identity including public task descriptors,
and state missing cases explicitly. Compare completion timestamps of
the primary first three archived paths with the selected fourth.
Stored timestamps are compared as written, without external clock
synchronization. These checks cannot establish independent random
sampling or identical user behavior. The outcome is the archived
reward indicator, not re-execution of the business or a live teacher.
