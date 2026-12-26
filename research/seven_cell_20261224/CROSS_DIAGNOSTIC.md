# Post-outcome diagnostic, not a new terminal test

Freeze the existing G1 (16) and G2 (8) and the two bases. Recompute group counts
for the 20 calibration and evaluation blocks. Verify exact published block
errors from four integers per group. All below is exploratory.

Condition on the 20 block sizes per group and total calibration successes in
that group. Randomly permute successes among the group's calibration slots,
independently by group. Hold the terminal target counts fixed. Analytically
separate the predicted gain in a stationary population, finite-sample variance
and train to test shift in success rates. Report the remaining discrepancy
of observed order versus conditional permutations, plus uncalibrated query
mass. Do not call these terms causal effects. This is a conditional reference
model, not a distribution-free assumption. Compute the exact rounded HIA
score expectation independently by summing hypergeometric probabilities.
Validate using 8192 T4 permutations per base, seed 61224037, and compare the
observed order to the conditional distribution. The GPU receives only aggregate
counts and probabilities derivable from them. Do not use any result to
revise the evaluated program or threshold.
