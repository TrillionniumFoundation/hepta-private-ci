# Fixed-body repair of an actual HCSN phase checkpoint

## Scope and identity

This study uses the saved final HCSNPD01 model at the pinned upstream commit. It does not reconstruct the unsaved pre-Adam body. The first 2,174 F32 words and eight-byte magic (8,704 bytes) are immutable. Only the final 490 words, a ten-by-48 readout and ten biases, may change.

The fixed prefix determines price interpolation, drive, analytic threshold hit, reset remainder, filtered spikes, phase, and the mean/last features. Readout edits cannot change these values. Each candidate is scored through the full native physical encoder from raw benchmark coordinates. Features are cached only for fitting.

Each patch records exact original and new F32 words. Its inverse writes original words rather than subtracting rounded deltas. The full inverse file must equal the original bytes and SHA-256.

## Direct program

Let H be the native F32 training features converted to F64, m their column means, and s their population standard deviations clamped at 1e-5. Set A=(H-m)/s, D=Y-mean(Y) for one-hot Y. The real-arithmetic objective

J(B)=||AB-D||_F^2+||B||_F^2

has positive-definite Hessian 2(A^T A+I). Its unique optimizer satisfies (A^T A+I)B=A^T D. The fixed head subproblem therefore has a direct solution without iterative gradient training. Map it to W=5(B/s)^T and b=5(mean(Y)-m(B/s)), then serialize F32.

Floating-point implementation is checked separately: relative normal residual and difference from an augmented QR solve must each be at most 1e-8. Failure stops execution. Actual serialized native logits determine test quality. The mathematical optimum of a squared objective does not imply an optimum of cross entropy, classification accuracy, or NDU.

## Training comparator

HEAD_ADAM64 starts at the actual saved final head, freezes the same native features, and uses 64 steps, batches of 192, learning rate 0.003, exact PCG64 index draws and recorded optimizer defaults. The 12,288 exposures are sampled with replacement; distinct coverage is counted. Adam uses cross entropy while ridge uses squared one-hot targets. Quality and cost are reported for every arm without equal-objective or global superiority claims.

The earlier upstream full-body Adam on T4 is background evidence, not a timing-matched competitor. No model forward or fit is added just to consume time.

## Arithmetic profile and order

Before fitting, compare complete outputs from the original and feature-extracted readers compiled on the same ROG host with identical pinned flags. Every byte for all 3,498 rows must agree. Separately compare the historical Rust scalar archive and retain word, class and event discrepancies; historical toolchain variation cannot be relabeled as exact reproduction. This distinction is set before the first forward.

Fit all candidates only from the 7,494 training labels and seal model/patch hashes before parsing test labels in this run. The test split has already been disclosed, so this is development replay, not blind confirmation. Report native accuracy, stable F64 NLL, paired fixes and breaks, and invariant event counts. A tradeoff or failure is retained. There is no automatic candidate selection or production adoption.
