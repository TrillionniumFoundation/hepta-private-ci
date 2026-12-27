# Independent scaling extension of the two-request V10 panel

Exploratory reuse of the two paired test splits. No tuning on evaluation labels.
Pool contiguous batches B = 2, 4, 8, 16, 32 in original order. Keep exactly B/2
readings of each type and one to three per job. Keep eta=3 and the existing
train-only lookup estimator. Compare the optimal fitted precommitment and
reallocation after the lowest-index committed read per request. Compare both
to the original pair policies. Check the pair digests. For B=16 vary one
sensor inventory by +1 and re-solve precommitment. This is a quantity
sensitivity test, separate from the fixed-inventory comparison. All outcomes
use the same actual score panel. Count any-error, multi-error and per-field
dependence. Paired bootstrap of 256 independent blocks of 32, 4,999 draws,
seed 458021. Report both signs. No new renderer quality or latency result.
