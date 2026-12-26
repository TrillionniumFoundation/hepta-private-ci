# Attribute only utility observed after a source is visible

Use the identical [online feedback](../online_feedback/PLAN.md) A
groups, three B-trained base models, mixed-precision sufficient
statistics and Q8 packets. This is an offline exact attribution audit
of that ordered replay. It does not pay rewards or prove provenance.
Bind source before fitting and every coalition's coefficient digest
before re-evaluating trajectories, including the extra dev panel.

## Value function

Let v_t(S) be baseline minus corrected Brier averaged equally over
distinct dialogues in source t for feedback set S, always excluding t.
Average the three seeds on the same dialogues. Use the signed value,
including negative outcomes, and no rounding or truncation of credit.
Compute all 256 eight-source statistics and coefficient vectors, plus
the vectors needed to count an extra copy of source 0. Preserve source
order in floating summation. Verify all prefix predictions against the
online report.

For each target use the exact Shapley formula over only the available
preceding sources, ordered-prefix marginal, and deletion from the full
preceding set. Report the per-target contributions and aggregate with
the same post-first dialogue weights used online. Check efficiency of
Shapley and the ordered increments without renormalizing deletion
effects. Source 7 has no later cohort in the original sequence, so
there is no observed online utility attributable to it. No future
source may enter a causal value.

Exhaust all 40,320 synthetic arrival orders using precomputed values
for the 128 target-excluding sets per target. Report reverse order,
ranges, mean, negative count and last-position effects per source.
Separately score the deliberately noncausal all-other-source oracle,
labeling its invalid use of later feedback. No historical event
timestamp claim follows from permuting simulated sources.

## Additional source panel

Use the pinned SGD dev tree b6cdf2665e8c2968a4dfe3438d3c5c3dea3a99f7
at e852981ae34990f4358979625854259302feaa78, all 20 dialogue files.
It was used by other projects including transfer_domain/methods. It is
outside this relay's training but not a new or secret evaluation set.
Drop all histories matching train or test and keep only the first
occurrence of each remaining user-history digest. Count every exclusion.
Use the original user-visible features and target definition. Restrict
dialogue service lists to post-hoc stratification by all services in
the train schema, no service in the train schema, or a mixture. Do not
feed identities into the model. Compute exact eight-source Shapley
and deletion effects for this additional panel and each nonempty
stratum. Report individual histories only in aggregate. Give paired
dialogue-level bootstrap intervals for the overall dev utility and
each Shapley value, 4,000 draws with Bonferroni tail adjustment for
the eight source values. Report intervals as descriptive, not a
contract for future user rewards.

## Replication and checks

For both primary online order and the overall dev panel add a ninth
identity copying the same source 0. Compare counting the data twice,
deduplicating the coalition's training rows while retaining two voters,
and merging the duplicate into the original player *before* attributing.
Show combined duplicate credit, total utility and changes to other
players. Verify both duplicate identities are symmetric and the merged
game recovers all original values. No claim that real-world identities
or source ownership can be inferred.

Require prefix Brier and efficiency errors below 1e-10, no credit for a
source on or before its own arrival, no nonzero last-source online
credit, no history overlap after exclusions, and equality of the
merged game with the original. Separately test whether the full model
improves dev overall and every nonempty service stratum. Report harm,
change of sign, missing future evidence and all failed checks. No
adaptation based on these scores.
