# What feedback was complete before a teacher could be chosen?

Use the [same public tasks](../direct_repeated/README.md) and the
previously frozen rates. Ascending trial number need not coincide
with the archive clocks. Distinguish simulation replay in trial
order, a hypothetical fourth decision after waiting for all three reports, and a fourth decision made at the earliest recorded
start time of any of the three fourth trials for that task. The
last cutoff is an offline diagnostic based on timestamps, never
a live signal available from a competing teacher.

On the first three trials take the same primary training order as
before. At the common fourth cutoff give the learner only those
selected terminal bits whose logged completion timestamps are at
or before the cutoff. For each teacher that finished in time use
the same posterior mean as before, keeping p unchanged for missing
feedback. Test the legal-choice control restricted to the trained
leader without new feedback. Separately estimate how much historical
training evidence itself was complete by each cutoff. Replace the
trial-order rates with historical training counts plus a fixed
Beta(1,1) prior, and freeze the primary order from rates at the
earliest initial start. Charge all four calls to every selected
schedule, including calls with late reports.

Report counts of actually visible feedback, simultaneous conflicts,
missing or noncomparable timestamps and fourth-call earnings. Include
same-teacher-only chronology and explicit lower and upper bounds for
what a late bit could change without reading its value. Recompute
after deliberately dropping each already-visible response in turn.
Retain sensitivity to the shared environment and prompt differences
and never call this a live causal effect. No private text or task
ids leave the replay. Preserve fixed model order, ties, per-switch
sensitivity, paired task resampling and the original held-out split.
