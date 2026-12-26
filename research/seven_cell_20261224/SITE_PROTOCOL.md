# New site, a bounded sensor decision and a real shared Stem

Freeze before acquiring UCI Room Occupancy Estimation 864. The official
metadata lists 10,129 samples in a different setup at nominal 30 second
intervals, four light and four temperature channels, CO2 and a room count.
Treat any count above zero as occupied. No controls on people, equipment
or real services. Two experiments share data, so they are not independent
replications. No use of the sealed HAR evaluation E. No claim to recreate
the original study, population, role grants, deployment or open-ended RSI.

Keep file order. Record nonmonotone, duplicate and >90 second timestamps.
Use disjoint file windows and report continuity exceptions. Both tasks
use sample index, not a fixed forecast duration. No reordering, joining
to outcome in advance, or removing unpopular periods. Split after row
6,528 (one-based). Fit only on the prefix. The last 3,601 rows, if the
published size agrees, stay out of model construction. Record source,
settings, compiled inputs and test predictions before scoring outcomes.
Separate process views and digest checks are not third-party custody.

## A. Two-step transfer with missing support

Reuse the two-minute study's pairing, 8 free states, half-open daytime
interval and CO2 cutoffs, but sample at the new site's native frequency.
Use S5_CO2. Buy one bit indicating maximum of S1 through S4 light at
least 50, an experimental cutoff for the new sensor array, for 1/32.
Keep the same Q22 count scale, priors, horizon and one purchase per pair.
Recompute the original native policy on all 3,264 prefix pairs. Test
unchanged never, first, second, myopic, two-step and forget controls.

Add one intervention. If either value of the first light bit has fewer
than 16 actual training pairs in the first state, buy immediately.
Only for an unsupported first-state / light combination (count <16)
pool a paid prediction across first contexts, conditioning on light
alone at step one and on the retained light and current free state at
step two. Derive those marginals from the same prior-smoothed training
table. Otherwise use the two-step policy. Compare separately forced
buying alone, pooling alone under unchanged actions, and always buy
first plus the same pooling. On an odd singleton use the one-step policy
before applying the same support rule. Require strict improvement of
the combined rule over all original controls and the pooled fixed-first
arm in paid per-sample loss. A tie or missing difference in actions
cannot demonstrate a decision improvement. Report support, timing,
per-state contributions and losses even on failure.

## B. Physical encoder, causal heads and two generations of Q24 learning

Form disjoint 17-row windows per segment. Consume the first 16 samples
to forecast occupancy at sample 17. The two learning generations use
128 training windows then 64 validation windows each, consecutively.
No test reuse for training or selection. C uses all complete windows
in the remaining segment, with trailing rows counted. Only four
temperature channels, CO2, and its causal within-window first difference
enter this task. Do not use archive-provided slopes, paid observations,
PIR, sound, time of day, or past occupancy as input. Use fixed physical
scales and bounded features. Time coordinates are sample index times
160,000 in the Reader's native A1 distance profile, not wall time.

Use the repository's FrozenQ24ProjectionStemV4, one six-to-twelve fixed
projection, and the real causal V3 Reader. Compare shared and separate
physical encodes on validation, verify exact per-head scores, content
identity, 136 attention pairs per head, and actual forward counters.
Reject invalid input binding, expiry, incompatible head, duplicate and
insufficient attention budget without consuming a forward. Verify that
restarting from frozen parameters preserves prediction bytes. Query
and key are fixed, 25 parameters are plastic. Compare two learners,
each starting from zero value/local and bias 1/2. One uses eight
sequential batches of sixteen with native A1 eligibility and update.
One uses native eligibility rows and box-constrained least squares.
Use the actual Rust scores to form update records and validation loss.
For each learner, keep the proposed parameters only if the new validation
sum of squared errors is strictly smaller than its own previous head's.
Otherwise keep that head. Use the resulting parameters in later actual
reads. Report both lineages, a constant half and the smoothed frequency
of all training-role labels. Require strictly lower test Brier than
both constant controls before claiming a predictive gain. Also compare
the two learners directly. A warm-up, one subset or failed generation
is not a completed two-generation study.

No shared numerical speedup claim from counts alone. Include duplicate
control work, native status and error checks, training, validation, and
cold test reads. Test result identities and source are pinned, timers
are diagnostic. This is a new research protocol, not a rerun of the
7 × 8 × 2 HAR ledger or ordinary daemon authority.
