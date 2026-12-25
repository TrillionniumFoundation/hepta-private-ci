# Two simultaneous four-output jobs

New paired draws. Freeze the V10 stratified checkpoint. Use two independent
uniform scene codes per batch (including both known and previously held-out
combinations), with the published observation process and independent seeds.
Each delivery must have exactly one semantic code and all four renderers. Four
expensive reads per batch, exactly one text, one audio, one still and one
video. One initial read per job on distinct modalities, then distribute
the remaining two in one simultaneous decision. No planner may see unpaid
outputs. This is a fixed mix of encoder work, not a fixed execution time.

Train on 12,288 normal observations (seed 462431, sensor offset 341000000).
Evaluate on 4,096 new pairs per arm (seeds 462432/3, offsets 342000000
and 343000000, second arm switches to the V10 stressed noise and voice).
Use V10 semantic loss .45 any error + .55 fraction wrong and CE with eta 3,
equal weight per request, cluster resampling by pair. Single-output exactness
is secondary. Primary comparisons are feedback vs the best committed split
under the same model and vs reallocating without choosing the first actions
for their information. Report all signs. Compare uniform allocation, quality
of the underlying prediction and price of planning separately. Use full
logged panels only for fitting or counterfactual replay. Check live actions
and deliveries on the first pairs. No claim of open-domain generalization.
