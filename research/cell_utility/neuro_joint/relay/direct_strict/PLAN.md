# Exact same-prompt ceilings and missing alternate support

Retain the public tasks, teacher cycle, explicit offline equality
audit and six context classes of [the original hindsight study](../direct_cut/PLAN.md).
Keep cost .10. No new features, fit or action. In particular an
input cannot use a trial ID, a task ID, prior outcome, alternate
teacher prompt or whether that prompt matches. Missing original
requests always retain.

Before choosing replacement, a map must treat all occurrences of a
class identically. Within a task, equal first-user UTF-8 text implies
equal approved cue bits. Therefore switching a class switches all
requests in each of its exact text groups. Separate these cases.

1. Require all switched trials to have a distinct exact-text partner.
   Unswitched trials do not require one. If any class member lacks
   capacity anywhere, the entire class is infeasible for switching.
   Bound the best minimum and best maximum net gains under allowed
   rearrangements. Report the same calculation on the three-byte cue
   relation as a separate sensitivity.
2. Allow maximum-cardinality matching of switched trials only.
   Treat every unmatched result as unknown in [0,1], paying every
   launch. Compute best guaranteed gain and best possible gain over
   deterministic maps. Never use missing support as a deployable input.
3. For a much stronger, deliberately separate data restriction, count
   tasks admitting a complete four-trial exact assignment regardless
   of which trials switch. Do not impute that support on other tasks.

Use both trial and equal teacher-panel weights. Analyze each service
panel separately as well. Record eligible, barred and strictly
profitable class counts, switches, bounds and the fraction of trials
with no strictly matchable permitted class. Use exact integer arithmetic.
Cross-check every selected witness through independent exhaustive
assignment. Verify synthetic cases by enumerating all deterministic
maps, assignment extrema, duplicated prompt multiplicities and
missing inputs. Verify the old training-only table against these
hindsight bounds without changing any of its decisions, and explicitly
mark nonadmissible tables. Reproduce twice, keeping only aggregate
results and no text or per-prompt entries.

No positive maximum is an estimate of transfer performance. Uniform
improvement requires a positive minimum even after all unmatched
results take their least favorable value. A zero upper bound applies
only to the declared deterministic class, matching relation, cost,
static archive and exact objective.
