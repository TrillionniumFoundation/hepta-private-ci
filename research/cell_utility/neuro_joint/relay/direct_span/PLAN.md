# Shared low-rank readout edits under both upload caps

Use all 24 previously exposed public arms and the same ownership, task
weighting and ridge penalty 4. Retain C, the original raw bitmap cap,
and C', the tighter minimum of four realized complete uploads. Preserve
all prior comparisons with their actual bytes, including over-budget
failures. Freeze code, then coefficients and communication receipts,
before scoring. No outcome-based selection.

## One shared solve

1. Reproduce the [8-bit quantized warm average](../direct_line/PLAN.md)
   with identical count exchange, local fits and anchor broadcast.
2. Construct a public orthonormal dictionary E of d directions that
   includes the intercept when d is positive. Append one direction z,
   the unit-normalized remainder of the anchor orthogonal to E. If
   this remainder has norm below 2^-30, use a zero placeholder and omit
   it from the solve. Count the placeholder in the budget.
3. On each owner, form the projected design with columns AE and Az.
   Send the symmetric upper d by d Gram and d target moments in
   binary16, plus the d cross moments with Az, its squared norm and
   target moment in binary64. At the root use the original unencoded
   contribution for its own partition. Project the symmetric pooled
   approximate Gram onto the positive semidefinite cone, report all
   repairs, add the known ridge metric and solve only this small
   system. Measure a separate unquantized centralized fit in the same
   subspace to distinguish transport error from representation error.
4. Broadcast the d+1 binary32 coefficients. Reconstruct the actual
   binary32 model on each owner. Independently evaluate the exact
   dyadic squared loss difference versus the warm anchor, return a
   conservative binary64 upper endpoint, and include the root's exact
   ridge change. Accept strictly negative certified changes only.
   Broadcast and account for the final one-byte decision on every link.
   Rejections retain the shared anchor.

## Resource-matched dictionaries

The primary uses d=26 with intercept followed by structural columns
2,3,4,5,6,7,8,10,11,12,13,14,15,16,17,18,19,20,21,25,26,27,39,40,44.
The intercept is column zero. Append remaining structural columns in
ascending order for wider budgets. Use the same frame shapes, d, one
warm direction and coefficient precision in three controls.

- Sample structural coordinates without replacement, seed 318163.
- Rotate the 64 structural coordinates by a normalized Sylvester
  matrix with a fixed seeded column permutation.
- Mix those structural columns with normalized 256-coordinate lexical
  Sylvester columns using equal energy and fixed seeded permutations.

All dictionaries contain the intercept first. Also run warm scaling
alone and affine calibration with an intercept. Preserve the unchanged
anchor as a no-edit baseline. Every 26-column choice costs 13,587 B
including the replicated headers. Compare this with 13,580 B for the
first complete 8-bit line-search iteration. For each cap separately,
also run all four dictionaries at the largest d up to 65 that fits,
chosen solely from the declared packet lengths. Share identical d
results across labels in the report and never count them as additional
independent arms.

## Measurements

Report objective changes, unquantized subspace gap, rounding and
transport gap, coefficient discrepancy, eigenvalue repairs, failed
allocations, actual packets, retained state and sequential timing.
Separate setup, moments, small solve, integer checks and offline audits.
For each configuration score clipped target probabilities, task-weighted
Brier and strict >.5 hit, maximum probability drift and changed actions
relative to the original centralized fit. Test primary superiority over
the 8-bit anchor, full model average, prior primary line solver and
each equal-byte low-rank control, plus absolute centralized Brier
drift at most .001 in every panel. Keep nonprimary comparisons
exploratory. Include six pair arms separately. Use in-memory frames only
and do not make a privacy or deployment claim.
