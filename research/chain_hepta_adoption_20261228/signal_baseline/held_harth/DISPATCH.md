# Measured fixed routing cost on HARTH

This is an exploratory follow-up on the already observed HARTH rows.
Use HARTH, Logacjov et al., UCI 10.24432/C5NC90, CC BY 4.0,
https://creativecommons.org/licenses/by/4.0/. Transform these windows
as in the preceding crossed experiment. No additional data or tuning.

Fix weights (72,18,10) and Python Random seed 202612290269 plus the
test parity. S uses the spectral baseline. D partitions into S,V,W
before feature construction. M pools the S and V feature transformation
then separates the two linear readouts. Compare both to complete single-arm
predictions on exactly the original held rows. Require all decisions to
match the chosen arm. Report subject and activity reductions, any loss
beyond five points, minimum recall, lowest person and equal-person mean.
Keep this single routing realization even when unfavorable.

After one warm pass of each path execute all six permutations per fold.
Reverse the permutation order on the second fold. Include fresh assignment,
gather, feature, readout, decision and scatter in the two routed times.
Report sum of per-fold medians and all 36 within-repeat combinations
relative to S. Test the exploratory +20% ceiling separately for both.
Exclude imports, source preparation, normalization, fitting, correctness
comparisons and aggregation. Retain the cost of three resident models.
No blind acceptance, no service overhead, no remote-user claim.
