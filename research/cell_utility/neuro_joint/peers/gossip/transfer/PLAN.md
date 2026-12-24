# Does action-error complementarity transfer to another assistant and domains?

Local public τ² Git tree 9daa383b5fe51615248e320759c86a9e100ba5fa has
the following base archives. Only hashes, schema and metadata, assistant
names and trial/ID coverage were checked before this plan. No outcome or
response statistics were inspected. The earlier experiments in this research
tree do not name these blobs. All task IDs overlap earlier panels and the
simulator model is shared. This is a fresh assistant source for this line
of work, not new independent task identities or independent people.

| Domain | Public GPT-4.1 mini blob | Tasks |
| --- | --- | ---: |
| airline | cfd3fc81927dab2ed942251ee5b4066e6a78cb1c | 50 |
| retail | 8a55836aa5e9ed735c9900c0e357b1dd80f71c28 | 114 |
| telecom | dbf2417f7878315b80fc9c9605a9dbf93fe04fd6 | 114 |

Use no previously fitted graphs, heads or learned dictionaries. One endpoint
per domain and trial, 12 total. Use the existing assistant-visible 64 prefix
bits and the binary next action (tool or reply), never target rewards. Within
each domain sort by the existing blinded task_root and split at floor(n/3)
and floor(2n/3). All trials of a task stay together. Fit, select, and score
on distinct sets. No scoring labels update state. Report empty or excluded
episodes. Recheck that changing score labels cannot alter selection.

For calibration use prefix bits [0,11,2] for 8 coarse bins, [0,11,2,3,4,5]
for 64 shared slots, then the entire prefix for private fine counts. At each
level apply four virtual observations centered on the previous estimate,
starting at 1/2. Quantize the shared probabilities to nearest-even uint16.
Let q be the local fine estimate and s = 4/(fine count + 4). Sharing peer j's
slot probability shifts q by a times d = s (p_j − p_i), 0 ≤ a ≤ 1.
On each client's middle split, compute the equal-task moments of (y−q)s
and s² in each slot, each as sums normalized by full task length then averaged.
Only these two 64-float64 tables and 64 slot probabilities enter a centralized
matching service. No identities or raw rows in its scoring rule. Order by
packet contents for tie breaking.

Choose the best directed coefficient against every peer from the exact
quadratic validation Brier reduction 2a E[(y−q)d] − a² E[d²] minus a²/256.
Maximize the sum of both directions across six disjoint pairs by enumerating
all 10,395 perfect matchings. Zero coefficients allowed. Compare to the
exact uniform random matching expectation with identical coefficient fitting
and bytes, solo, validation-only per-slot correction s times a bounded shift
with the same ridge, local refit on both available splits, uniform peer
mean with fitted coefficient, and joint full nonnegative weights summing
to at most one with the same squared-norm penalty. Verify the full solution
by a first-order gap and the moment identity against explicit predictions.
Simulate and count packet lengths, coordinator cost and compact full delivery.

Primary evidence requires lower held-out task Brier with strictly negative
paired 95% whole-task intervals (4,000 draws, seed 2412267) and no lower
task hit rate versus all controls in each domain. Threshold ties within
1e−12 count as misses. Also report the distribution over random matchings,
the frequency and direction of cross-domain assistance and limitations.
No transfer of authority, user data, privacy or broad model-quality claim.
