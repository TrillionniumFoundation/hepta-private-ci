# What can be established by duplicates alone?

The original call name and complete argument map identify a symbol.
Keep its argument lists ordered. A write can be eligible only if its
recorded and simulator responses both indicate success. The adjacent
filter deletes all but the first eligible occurrence in each consecutive
run. The first and last filters each preserve one eligible occurrence
of every eligible symbol, and the no-error version abstains on any
ineligible write. All preserve the failed calls and order of surviving
calls. Reject a proposal if any surviving call's failure flag differs
from its original simulator flag. The untouched path is then reused.
This fallback does not require hidden goals or another speaker.

The hindsight reference enumerates subsets of occurrence indices.
For duplicate-only deletion it retains every ineligible occurrence,
at least one eligible occurrence per eligible symbol, and all surviving
failure flags. Every returned filter path is a member including the
unchanged original. Arbitrary deletion removes these extra constraints,
allowing any subsequence including the empty one and any error effects.
Both are bounded by the original call count, not peer actions. A fixed
selected speaker's answer mask gates both comparisons. These are upper
bounds in their respective languages with a known target. Repeated
indices leading to the same path still count separately for work.
With n submitted writes, the exhaustive evaluator runs 2^n subsequences
and n times 2^(n−1) simulated calls for positive n. Checked separately
for the no-call case. Shared base selections reuse their oracle once.

A two-world counterexample prevents any universal no-regret promise.
Let one accepted write add one unit to a counter. The identical
visible path consists of two accepted writes. A target of one unit
requires deduplication and a target of two requires retaining both.
Every deterministic decision fails in at least one world. If the
drop probability is p, the maximum failure probability over the two
worlds is max(p,1−p), at least one half. Neither error-free execution
nor identical symbols resolve this ambiguity. Adjacent idempotent
writes would preserve state and yield no terminal-state benefit.
Nonadjacent repetitions cannot be removed on idempotence alone when
an intervening write changes state.

The paired archive audit measures the consequences in a pinned local
simulator only. No original assistant response has been regenerated,
and its retained communication mask can disagree semantically with
the altered state. No participant data, requests or changes are sent.
