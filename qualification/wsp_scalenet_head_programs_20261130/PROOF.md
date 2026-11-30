# Finite head programs: mathematical scope and frozen construction

## Input and computation

The fixed input is three old16x64 heads, an old3x64 center, three already
computed CCA16x64 heads and their3x64 center, and the original and CCA_BOTH
normalized TRAIN embeddings for the same3x2048 paired rows. The arrays are F32.
The outer owner binds their actual checkpoint, source, selected indices and
cache identities; this pure array module cannot infer those relationships.

Let O_j and C_j be the old and CCA normalized row-embedding matrices. Form the
single shared16x16 cross moment M=sum_j C_j^T O_j in F64. One SVD M=U S V^T
gives R=U V^T. No second SVD solution, sign convention, random restart or
development metric is used to select R, including in a degenerate singular
subspace. The actual returned R/S/M words and source/runtime are retained.

For each view, materialize aligned_j=F32(R^T W_CCA,j). Compute strictly positive
weight-Frobenius norms in F64 and s_j=norm(W_old,j)/norm(aligned_j).
Materialize target_j=F32(s_j aligned_j). This matches a weight norm before the
last storage rounding, not an output-RMS norm and not an exact post-rounding
norm identity. Zero/nonfinite norms and F32 overflow reject the complete
generation. There is no clipping, replacement candidate, or adaptive grid.

The fixed alpha list is[-.5,0,.25,.5,1]; beta is[0,1/16,1/8,1/4,1/2,1].
Alpha-major/beta-minor order gives exactly30 retained candidates. The center is
F32((1-alpha)c_old+alpha c_CCA); the head is
F32((1-beta)W_old+beta target). Products and the sum are performed separately
in F64 before the F32 cast. Coefficients0 and1 copy the respective endpoint
words directly. In particular index6 is named KEEP and preserves every
original head and center word, including negative zero. The outer owner
preserves every other tensor and scalar in the complete model.

## Why the Procrustes formula has this direction

For an exactly orthogonal R,
sum_j ||C_j R-O_j||_F^2
=constant-2 trace(R^T M).
Writing M=U S V^T reduces the trace to trace(S V^T R^T U), which is at most
sum_i S_i because the diagonal of an orthogonal matrix is at most1. R=UV^T
attains this upper bound. Rank deficiency may make the optimizer nonunique;
the one numerical SVD return is the frozen deterministic proposal rule.
This is a global optimum of this ideal orthogonal alignment subproblem only.

Embeddings are rows: Z=(H-c)W^T. Right-multiplying rows by R requires replacing
W with R^T W. The same R must be used for all three views. Independent rotations
per view generally change cross-view similarities and have no such invariance.

## Exact real normalization, the epsilon boundary, and stored F32 words

Define N_eps(z)=z/max(||z||_2,eps), with eps>0. Orthogonality gives
N_eps(z R)=N_eps(z)R for every z, including zero and sub-epsilon vectors.
Consequently a common R preserves every cross-view dot product, rank and the
original pairwise contrastive objective in ideal real arithmetic, even with
this epsilon clamp. No above-epsilon condition is needed for this rotation
statement.

For a positive scalar s and nonzero z, equality N_eps(s z)=N_eps(z) is assured
when both ||z||>=eps and s||z||>=eps. It is not generally true below or across
the clamp: at ||z||=.75eps, multiplying by2 changes the normalized magnitude
from.75 to1. Zero is a separate trivial equality. Different positive scalars
per view preserve normalized similarities only where the relevant rows meet
the conditions.

The numerical SVD R is not exactly orthogonal, F32 head materialization and
mixed-precision dot products do not commute exactly, and final target
rounding need not preserve Frobenius norms exactly. Therefore ideal invariance
is a rationale for alignment, not permission to reuse old scores or declare
the new endpoint bit-identical. The outer evaluation must report actual
stored-word embeddings/objectives, epsilon-trigger counts, and endpoint
changes. This module explicitly marks F32/epsilon invariance unverified.

## What the finite search can establish

The outer owner evaluates all30 complete stored candidates with the unchanged
original full2048 TRAIN objective. It retains every finite computed loss and
all costs before choosing exactly one minimum; exact floating-value ties use
KEEP first, then the original list index. Missing/nonfinite candidate results
abort this selection instead of silently shrinking the candidate set.

Because KEEP belongs to the list, the selected reported TRAIN loss is no
greater than the reported KEEP loss. This is a finite enumeration property
of the observed computed losses. It is neither global optimality over all
weights nor an exact-real-loss certificate, and it says nothing by itself
about DEV, reused held data, unseen worlds, or financial outcomes.

Only the selected TRAIN winner meets the predeclared DEV gate: strict meanR10
improvement and no meanMRR loss against KEEP. DEV cannot select a different
grid point when the TRAIN winner fails. All held outcomes remain descriptive.
The historical DEV/held data have already been used; this is a new development
method, not an independent statistical confirmation.

The original BP comparison uses batches of24, whereas this finite selector
uses all2048 contrastive negatives together. The input rows match but the
objective computation grant differs. Improvements cannot be attributed
solely to absence of gradients. This method uses training data and numerical
optimization (one SVD plus finite loss search); it does not retrain the encoder
or use parameter gradients. Existing CCA outputs and feature caches are reused.

## Qualification scope

Three new deterministic manufactured array groups cover common-rotation
orientation, fixed weights/scales/grid/endpoint copies and immutable inputs;
ideal epsilon/single-view counterexamples; and bad-array, forced SVD failure
and overflow refusal. No actual checkpoint, dataset, Torch/GPU, encoder,
objective or DEV result is used. Complete child CPU/wall and attempted versus
completed matrix/SVD/materialization work are retained. These controls do not
establish actual candidate quality or an authentic input pairing.
