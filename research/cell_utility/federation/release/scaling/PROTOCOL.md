# Distinguishing dimension, slot count and repeated releases

Register this follow-up after the [full-moment failures](../results.json).
The A proxy and previous scores are known. No B execution. Use the two
archival demonstration sets and the same 60 surviving slots and 16
expirations as the [previous schedule](../PROTOCOL.md). No corrections.
Change the estimator explicitly so that all comparisons here have common
public per-row and per-task norm bounds. The earlier unnormalized ridge
score is context only.

## Inputs and counterfactual scale

Compare all 64 feature bits with a fixed eight-bit projection at offsets
0, 1, 5, 6, 9, 10, 11, 12. These are identity field availability, pending,
delivered and the four public intent cues in the original student encoder.
Append a bias and normalize the entire training row to unit Euclidean norm.
Use one-hot labels and all eight actions in each of the three stages.
Do not impose a business-rule action mask. Average outer products within
each task, giving each nonempty slot total weight one across stages. A slot
without demonstrations has zero contribution.

Keep four populations separate. First use the actual 60 archived survivor
slots. For a simulation conditional on this public empirical distribution,
draw 6,000 artificial slots with NumPy seed 24122801. For each draw choose
one of the 60 donors uniformly, then sample its original number of rows
with replacement from its own demonstration rows. Use nested prefixes of
60, 600, and 6,000 such draws. This bootstrap is a hypothetical workload.
It has at most 60 distinct source slots and is not additional independent
user evidence. The bound below protects one artificial slot conditional
on a fixed public generator. It does not protect the underlying donor.
Show separately that copying every real slot m times gains no sensitivity
advantage when all m copies remain one protected unit.

## Mechanisms and proof

At public slot count n let G and B be the averages of the stage-specific
task Gram matrices and right-hand sides. Use block diagonal G and stacked
B for notation. Zeroing one slot keeps the denominator fixed. The Euclidean
sensitivity of concatenating the upper triangles and all right-hand sides is
at most sqrt(2)/n. Each individual row contributes an outer product of two
unit vectors to each part. Triangle inequalities cover the within-task mean.

Compare release of these moments to direct release of all coefficients of
W = (G + λI)^(-1) B. Use λ in {1/32, 1/2}. Stack augmented stage-specific
rows in X, with the square roots of their normalized task weights also
applied to Y. Then ||Y||_F ≤ 1. Singular values of the regularized inverse
map from Y to W are s/(s² + λ) ≤ 1/(2 sqrt(λ)). Therefore ||W||_F ≤
1/(2 sqrt(λ)). For W' omitting one slot with unaveraged task matrices
G_i and B_i, the two normal equations give

    (G + λI)(W - W') = (B_i - G_i W') / n.

Since ||G_i||_op and ||B_i||_F are at most one, direct coefficient
sensitivity is bounded by (1 + 1/(2 sqrt(λ))) / (n λ). The bound is
sufficient, not necessarily tight.

Use either one final release or 17 successive snapshots at n = N+16 down
to N, where N is the survivor count. The 16 old slots expire in the public
order. Let c denote the applicable sensitivity numerator. Independent
Gaussian noise in each release is calibrated using the concatenated bound
c sqrt(sum_n 1/n²) and the [earlier likelihood-ratio proof](../PROTOCOL.md).
Use ε in {2, 8}, δ = 10^-6. Score the latest snapshot only. Simulate its
marginal noise directly, charging the complete transcript. Do not assume
older snapshots can be averaged as identical means. For joint accounting
charge every independent run and setting. Exact public controls offer no
actual secrecy.

## Evaluation

For noisy moments use the symmetric upper triangle, project negative
eigenvalues to zero and apply the same fixed λ as the exact estimator.
For direct release perturb W. Protect the native output range in both
cases by dividing each stage by max(1, maximum row L1 norm / 7.9), where
rows are action coefficient vectors including bias. Expand missing features
with zeros and round to Q24. Inference uses binary features with bias.
Omitting the common positive row normalization at inference preserves the
ordering of the quantized head's scores in exact arithmetic.

Use 32 independent latest-snapshot draws per cell, NumPy seed 24122802.
Loop over archive, synthetic 60, 600 and 6,000, then feature count 64 and
8, λ ascending, release count 1 and 17, mechanism moments then direct,
ε ascending, replicate last. Report unperturbed scores, means and dispersion,
approved write completion, wrong proposals, ranges, logical float64
message bytes, and sensitivity. Verify a representative model for each
dimension and mechanism against the original Rust replay and A simulator.
Use the same descriptive pass thresholds as before, always relative to
the single previously published exact retained baseline (752 completions,
376 approved writes and 1,404 wrong proposals). Also report changes against
each setting's own clean comparator. No tuning, source deployment or claim
about future real users.
