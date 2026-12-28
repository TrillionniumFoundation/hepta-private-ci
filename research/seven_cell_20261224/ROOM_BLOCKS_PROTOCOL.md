# Sensitivity of purchase and memory decisions to contiguous training periods

This is a supplementary test. The original UCI 357 predictions have been
specified. The fitted table shows that including future reuse changes
three of eight first decisions at the primary price. We have not scored
the held-out predictions. The primary rule and success criterion in
ROOM_PROTOCOL.md remain unchanged.

Partition the 4,071 chronological pairs into 69 disjoint training blocks
of 59 pairs each, with no discarded pairs. For each of 8,192 replicates
select 69 blocks with replacement. Use the deterministic SHA-256
counter stream defined in the implementation with rejection sampling.
Keep the original Q22 arithmetic, the same unit prior per atom, and
only price 1/32. Refit the full two-step policy for every replicate.
Run an identical original-table row as a positive control. Check all
probabilities and decisions on this row against room_policy.json.
Require an independently executed CPU comparison of integer outputs
from the accelerator. No test rows, labels, paths or identifiers go to
the accelerator. Inputs are aggregate public training counts by block.

Measure instability by the fraction of replicates purchasing at each
state. Predeclare a second policy: buy only if at least 3/4 of resampled
policies buy at that same information set. Estimate probabilities by
equally averaging the resampled Q22 conditional probabilities for that
read set, nearest half up. No change to opportunity sets or fees.
Use this rule also for the no-continuation singleton. Publish its
forecast hashes before scoring. Compare it to the original two-step
model and to the best ordinary control on each panel. No post-selection
and no new fleet, confidence, adoption or independent-site claim.

Block resampling measures sensitivity to training composition within
this single series. It does not create new data. The vote threshold is a
design choice, not a probability guarantee or a solution of the same
Bayes problem. Count all extra model fits and distinguish cheap test
lookups from the cost of estimating the decision table.
