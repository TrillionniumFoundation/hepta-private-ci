# Frozen eight-endpoint QR residual propagation diagnostic

Status: implementation review, before numerical execution. The exact-arithmetic
derivation is `QR_SENSITIVITY_AND_DESCENT.zh-CN.md`, commit `6bc133d`.
This phase does not run a new decomposition, linear solve, predictive fit,
parameter update, trial objective, teacher, encoder, future or scientific cohort.
It does not form a corrected u*. It keeps the original 600 true-H sensitivity
signs UNRESOLVED and the complete old results unchanged.

## Immutable inputs and unselected roster

Use the eight completed curvature checkpoints, in their original order:
streams 930823/930827 × models 860201/860203 × H/ordinary. They are the fixed
final K20 points, never selected using risk, spectrum or a favorable error bound.

`QR_BOUND_ENDPOINTS.json` SHA256
`a070d95861bc34e3dcc53bfb3787312a1f8fdb7c7dfcfefd8fcde9761f1993dc`
pins all 344 original array descriptors and all eight original checkpoint
manifests/INTENT/RECORD/NPZ file identities. The complete original archive is
`1918ed3d5934d972cfff23f9d3cdcb85d6d150dd7dc54f6931a3b079a4d085cd`.
Original RESULTS, full stdout cost return and COMPLETE are independently pinned.

Decode only these 13 saved arrays per point: a, F, r, M, Qa, Ra, the original
26 Ra singular values, CF, D, Qperp, the unsymmetrized horizontal true H, its
75 original eigenvalues, and the horizontal gradient. Verify the complete NPZ
key roster, then verify each selected array's exact FP64 shape, size and raw
SHA. This is 104 arrays / 27,074,112 decoded bytes; it is not a second decoding
of all 344 arrays. The whole NPZ file SHA still protects the complete carrier.
There is no TRAIN/native-state/target/future array load in this program.
Saved residuals and M/D are label-derived; their reads and arithmetic count.

Before reads and after completion, require the original UNKNOWN output path
`observability_train_v1` to remain absent. If it appears, stop; no silent merge
with the separately authorized replacement TRAIN execution. Its historical
execution/cost remains UNKNOWN regardless of this check.

## Fixed computation

Reconstruct only QaRa, QaᵀQa, QperpᵀQperp, Qaᵀr, T=Qperp⊗I3, R=Ra⊗I4,
Fh=FT, Mh=TᵀM, Dh=TᵀD, Ch=CF T, and Sh=Dh R−Mh. Independently multiply
Qaᵀ by the reshaped Fh to report the CF association/rounding discrepancy;
do not replace saved CF or revise the old horizontal Hessian.

Use Frobenius bounds e=||a−QaRa||F, η=||QaᵀQa−I||F and
ηT=||QperpᵀQperp−I||F. No SVD is needed for these norms. The original observed
Ra minimum singular value supplies s. Require η<1 and
sg=sqrt(1−η) s−e>0. No retry, alternate rank, precision or bound formula.
The chart norm bound sqrt(1+ηT) multiplies sqrt(original L²) in both epsF
and epsM; the actual saved chart is never silently made orthonormal.

At rho=0 compute the proof's epsu/epsr, then three separate components:
linear-elimination propagation, QR/operator replacement (including the η²
Gram correction), and the already returned triangular solve's residual
propagation. Sum these three only under the stated conditional interpretation.
All primitives, norms, intermediate scalar estimates and original epsH remain
visible. The original eigenvalues are only compared with this estimated scale
plus the unchanged old tau_round; no eigendecomposition or clipping occurs.

Important qualification: rho=0 isolates the linear-elimination component.
Residual assembly error, FP64 evaluation of the bounds and singular values,
matrix/eigen assembly and chart multiplication are not directed-rounding
certificates. The CF association discrepancy and original matrix/eigen checks
are retained as separate observed defects, not silently treated as zero.
No conditional sign count becomes an interval-certified saddle/minimum or
overwrites the original UNRESOLVED classification. If the new estimate is still
wide, report it without choosing a different formula after seeing the result.

## Fixed work caps and cost

Every point has exactly 10 prescribed matrix products and two Kronecker
products, with actual shapes and times retained. An independent source-only
shape inventory fixes 37,043,564 scalar multiplies per point / 296,348,512
for all eight before execution (plus 136,928 Kronecker scalar multiplies). Euclidean/
Frobenius norms, elementwise residuals and masks, scalar formula evaluation,
source hashing, decoding, retained bytes, JSON/NPZ encoding, fsync/readback and
outer time/RSS are all charged. Product counts are algorithmic scalar products,
not measured hardware FLOPs; nested timers are not summed as disjoint costs.

| Operation | Maximum new calls for all eight |
| --- | ---: |
| Matrix product | 80 |
| Kronecker product | 16 |
| QR / SVD / eigendecomposition / linear solve | 0 |
| Corrected u* / fit / update / trial / future / teacher / encoder | 0 |

H and ordinary use the identical code, operation shapes and failure rule.
This is an error-propagation diagnostic, not a compute-matched optimizer
comparison or evidence of task benefit. Include the original curvature cost,
328 completed block solves, 160 block rank-SVD/QR each, the entire named
upstream branch ledger, K3 missing timings and unresolved execution cost.
The named branch ledger remains a lower-scope account, not whole-project cost.

## Persistence and failure behavior

Run once in a new create-only ROG identity with the established Python/NumPy,
single-thread BLAS and bounded CPU fallback. Old Colab UNKNOWN/Kaggle403 are
not resubmitted. Source/protocol/pins are frozen before launch review.

Verify all original carrier identities before numerical work. Create each
member's intent before arithmetic; retain every returned intermediate array
and partial cost, then encode/seal/fsync/fresh-read its JSON/NPZ/manifest before
the next member. Invalid source stops the run. Numeric failure is recorded
without refit or retry and the fixed remaining roster proceeds where safe.
A process-level unobserved launch remains UNKNOWN and is not reissued.

Authority UNANCHORED, utility/adoption HOLD, retention NOT_ASSESSED,
old clock 5 observed + 1 UNKNOWN and all previous negative gates remain.
The proposed GN/Armijo comparison in the proof is not executed by this phase.
