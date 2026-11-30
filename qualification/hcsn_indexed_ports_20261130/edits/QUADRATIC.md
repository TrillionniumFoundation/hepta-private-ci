# Quadratic dual-channel transport

Let E(V)=V−2+V⁻¹ for V>1 and zero otherwise. Define q(s)=E(exp(2 asinh(s/2))) + E(exp(−2 asinh(s/2))). Exactly one continuation branch is active for s≠0, so its output is 4 sinh²(asinh(s/2))=s². At zero both sides equal zero and the derivative matches. This also gives a bilinear port (q(u+v)−q(u−v))/4=uv. Bipolar linear transport from the accompanying README supplies affine terms.

For class means μ_c, pooled within-class covariance S and class-centered skinny matrix U_c with U_c U_cᵀ=ρ S_c, define A=(1−ρ)S+.25 I and L_c L_cᵀ=I+U_cᵀ A⁻¹ U_c. Write D_c=L_c⁻¹ U_cᵀ A⁻¹. Removing a common input-dependent score gives the class-specific Gaussian discriminant

g_c(x) = xᵀ A⁻¹ μ_c − μ_cᵀ A⁻¹ μ_c/2 − log det L_c + ||D_c (x−μ_c)||²/2.

This follows from the determinant lemma and Woodbury identity. Implement the square of each low-rank projection by the exact bipolar equity identity. The entire representation is synthesized from empirical class means and scatter matrices, with no learned hidden gradient. A dense per-class Gaussian solve supplies a numerical reference. With 120 edit and anchor observations across 10 classes the total centered within-class rank is at most 110, requiring at most 220 quadratic and 20 bipolar linear cells. The two signs of each projection share its parameters.

## Fixed half-shrinkage and joint gradient results

Each pair is held-out new/old 10-way accuracy. Old scores competitive with incoming classes measure retention. Each method uses the same raw observations with parent-generated old-anchor labels or score targets as specified in the protocol.

| Corpus | Continuous quadratic, ρ=.5 | Joint price-bank BP, width 64 | Frozen linear discriminant | Quadratic/BP fit medians in ms | Trials within 1 pp on both endpoints |
|---|---|---|---|---:|---:|
| UCI Optical Digits, 1,797 | 94.10% / 87.82% | 88.37% / 83.94% | 90.79% / 85.47% | 2.11 / 109.76 | 24/24 |
| MNIST, 10,000 | 84.74% / 73.88% | 79.54% / 67.04% | 79.72% / 70.79% | 1.31 / 75.97 | 23/24 |
| USPS, 2,007 | 89.53% / 81.00% | 84.65% / 78.19% | 85.43% / 79.31% | 1.16 / 69.96 | 22/24 |

The highlighted fixed statistical model matches the dense QDA oracle's argmax on every example in every fit, including the reserved USPS study. Across the three datasets the largest fixed-model class-score difference after removing the common score was 1.71×10⁻¹³. The ordinary Gaussian statistical classifier therefore has the same predictive results. Four-fold training-only selection of the shrinkage parameter increased fit time and attained the paired 1 pp criterion in 20, 19 and 21 of 24 fits. Repeated fits share test examples. These timing comparisons start from an available parent and cover construction of all new deployed parameters and old-anchor targets. The CPU implementation does no neural pretraining.

The 64-unit BP and low-rank QDA are different model families. The accuracy result is conditional on handwriting, the number of labels and anchors, the discriminant distributional assumptions and the optimization budget. Price-family-specific superiority is not supported by equivalence to ordinary QDA. Fixed-feature head editing recorded separately was generally worse. Evaluating supervised generative editing on full autoregressive or multimodal language objectives calls for new evidence.

## Reproduction

The compact trial artifact has SHA-256 24b1656bbf21e04ea621ec4dd1806b447dab054301242f1918f012bfc2b19171. The machine-readable summary has SHA-256 591338b7e9872bc827ae62901f5bb6e98f243666791fe371705cfbace08803d3. The protocol was published at f4214efbb5acb389885d8df4da7ea8b97c47ffa0 before evaluation. Alongside the five files used for the CPU replay, fetch usps.bz2 and usps.t.bz2 from https://www.csie.ntu.edu.tw/~cjlin/libsvmtools/datasets/multiclass/. Their SHA-256s are 3771e9dd6ba685185f89867b6e249233dd74652389f263963b3b741e994b034f and a9c0164e797d60142a50604917f0baa604f326e9a689698763793fa5d12ffc4e. Set HCSN_EDIT_DATA to the local data directory and run OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python quadratic.py.
