# Frozen-encoder affine readout experiment

This stage provides a small, train-feature-only candidate generator, an isolated gradient baseline implementation and three manufactured direct-kernel controls. It does not open a checkpoint, start cloud compute, perform a model forward, evaluate private data or select a repair. The actual binding and execution of the training comparison remain explicit gates in PROTOCOL.json.

## Question and prespecified comparisons

For a row feature vector f, the original per-view readout is z = (f-c) A^T, followed by normalization with epsilon 1e-7. The primary 2-by-2 experiment uses the same old and proposed blocks in all four arms:

| Arm | Center | Head |
| --- | --- | --- |
| KEEP | original c | original A |
| CENTER | train mean mu | original A |
| HEAD | original c | spectral A_new |
| JOINT | train mean mu | spectral A_new |

The fixed spectral recipe uses only the 2048 training pairs. Each view is ridge-whitened; the concatenation's top 16 covariance eigenvectors are split into three readout maps. This optimizes a whitened spectral objective. It does not optimize normalized retrieval cross-entropy or an NDU objective. It is supervised by the pairing relation even though it uses no gradients. This NumPy implementation matches the mathematical recipe; it does not claim bitwise identity with a Torch implementation.

Three separately shuffled-pair fits preserve each marginal feature distribution while breaking the cross-view pairing. Three random perturbations match the JOINT change norm for each center and head block before float32 storage. They are fixed negative controls, not a random search. Stored parameter norms and changed-word counts are always reported.

## Why the center diagnosis is useful

Changing c by delta_c changes every unnormalized output by the same vector -delta_c A^T. Therefore a center-only edit is a shared output-bias edit. It cannot create an input-dependent distinction absent from the frozen representation. Centering at the training mean makes the unnormalized training-output mean zero. This algebra says nothing about normalized retrieval quality.

Among all center changes satisfying A delta_c = A (mu-c), the minimum Euclidean change is the orthogonal projection of mu-c onto the row space of A. The proof is the orthogonal row-space/null-space decomposition: the equality fixes the row-space part, while every null-space addition increases squared distance. The code uses an SVD with an explicit numerical rank threshold and reports the residual. Dropping a small nonzero singular direction is not an exact mathematical certificate.

## Removing arbitrary output gauge from edit size

For any common orthogonal matrix R, replacing all three heads by R A_j rotates every output by the same R. Real-arithmetic norms, cosine similarities and normalized retrieval scores are unchanged, including the epsilon floor.

Concatenate the proposed and old heads horizontally as N and O. The edit-size problem is min_R ||R N - O||_F subject to R^T R=I. With O N^T = U S V^T, R=U V^T is optimal by the orthogonal Procrustes identity. The minimized squared distance is ||N||_F^2+||O||_F^2-2 trace(S). This removes a meaningless eigenvector orientation from reported parameter movement.

JOINT_MINIMUM_GAUGE applies that common rotation and minimum center changes. It is an explanatory control for parameter distance and finite-precision effects. It is not another candidate selected by validation. Float32 quantization and matrix multiplication can change scores: actual stored outputs, action/rank flips and error must be measured. No bitwise invariance is asserted.

## Actual study gates

Before actual execution, bind the original complete checkpoint, exact data decoding and normalization, fixed training/DEV/held indices, numerical profile and an owned resource request. Extract each frozen-encoder feature once and share those exact bytes among all arms. Verify stock forward versus cached readout before editing. Preserve full originals and restore every tensor byte after each candidate.

Compare direct arms with gradient-based centers-only, heads-only and joint AdamW on the same feature cache, using fixed seeds 0/1/2 and 512 updates, with DEV-only selection among steps 0/32/128/512. The isolated gradient_baseline.py implements this later stage but has not run. It uses one CPU thread, 64 pairs per batch, the six directional cross-entropies at temperature0.15, AdamW(lr0.002, betas0.9/0.999, eps1e-8, weight_decay0.01), and gradient norm clipping at1. The batch differs from the original full-model training trajectory; this is a same-feature-information comparison. Its Torch version and actual resource must still be bound. The direct kernel never imports the gradient module. Report all fixed direct arms without selecting on held results. A historical held split is not a new independent test set.

All feature extraction, data transfers, cache storage/readback, solver work, gradient steps, validation and failure costs must be retained. Report both amortized readout fitting and the complete cost including shared features. This study does not substitute for fresh-world NDU control evaluation or a comparison with encoder training.

## Manufactured controls

1. Recover a shared latent signal from three analytically constructed views and show that pair shuffling breaks it.
2. Check real-function preservation and reduced parameter movement for the common rotation and center projection, including a rank-deficient head.
3. Check isolated factorial blocks, stored random-control norms, unchanged inputs and rejection of invalid numeric data.

These controls qualify the arithmetic implementation only. They provide no result about a real model.

## Review correction retained

The first three direct-kernel controls passed on 42ba3e11967d549f6fcd7290819c617bad9aee00 (run46365972480/job141671645306;0.101s). Independent review then found that numerical inequality misses a stored +0/-0 word change. The revised metric compares uint32 views of the original float32 words and adds a signed-zero assertion to the existing factorial control. That change requires one revised control run; the earlier result remains historical. No model was evaluated by either control scope.
