# Paired training composition intervention

This study follows the balanced four-regime experiment. It cannot alter
the decision of either preceding study. Freeze the design before generating
seeds 993001 through 993032. Use the same HIA integer step, zero parent,
three summaries, recursive program, initial state and loss in improver.py.
For each seed, generate two independent balanced batches, each with exactly
48 records from each regime, in the order used by shift.generation. Present
192 rows, then both batches together, for nine candidates each time.

* A uses the two balanced batches unchanged.
* B replaces every transient case with a switch. Keep the target and
  the eight underlying noise draws fixed. Subtract twice the target from
  the first half and add twice the target to the second half.
* C is a separate coupling of that same replacement. Keep every observed
  input fixed and reverse only the target on each transient row. By symmetry
  the replacement has exactly the switch distribution. Do not combine the
  two coupled contrasts as independent evidence.

Generate an independent 256 cases for each regime within seed and reuse
all test observations, targets and zero initial states across arms. Report
per-family and equal family mean squared error on the normalized scale.
The sole primary contrast is B minus A. Count sign wins, ties, and losses
by seed and report the paired two-sided t interval with 31 degrees of
freedom. A positive lower endpoint supports including transient cases in
this synthetic balanced objective. Report C minus A as a sensitivity check.
Record both program transitions, candidate training scores, summary choices,
per-seed development and test data digests, native call counts and costs.
Measure end-to-end process timing separately. Neither costs nor family
contrasts determine the primary result. Do not use this study for product
adoption, generator tuning, or claims of superiority to other agents.
