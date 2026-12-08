# TRAIN-only learned observation basis, fixed before new basis results

This stage tests whether a target-independent state-adapted observation basis
retains information that one arbitrary fixed projection discarded. It does not
change HCSN dynamics, population count, original event history or native owners.
The earlier fixed projection result remains H 0/4 and cannot be relabelled.

## Source and hypothesis

Use only the already exposed TRAIN prefix from
observability_train_controlled_v2, manifest
95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e,
TRAIN.npz
bca551c7120d597075e275279c1df00952f4f5d926d3ed46bce189fd53d9318a.
Do not open any previous future file. The separate source streams are
930823/930827, original model seeds 860201/860203, HCSN/ordinary,
dt=0.025/0.0125. Original 104-frame history/checkpoints remain unchanged.

The old information lower bound concerned only three inherited observables per
population. The 226-column aligned-state TRAIN oracle had far lower H residuals;
a fixed random three-dimensional projection failed on both TRAIN and new tasks.
The candidate now chooses the same three output directions from unlabelled
state statistics. This is a manually proposed mechanism, not an evolved RSI
operator.

## One fixed basis rule

For each of the eight stream/model combinations:

1. Read only the two aligned TRAIN state arrays. Keep the two held values
   separate. Reshape each sample's first 224 coordinates as eight 28-vectors.
2. Stack both dt views, all 64 physical times, four existing members and eight
   populations: a 4096 by 28 matrix Z. Both dt views receive equal weight.
   Those rows are correlated views and populations, not independent samples.
3. Do not center, whiten, reweight channels or use output labels. Compute one
   reduced float64 SVD Z=U S V^T. Set P to the first three right singular vectors.
   Keep k=3 for every backend/seed/stream; no rank search or variance threshold.
4. Resolve each column sign so its largest-absolute coordinate is nonnegative
   (first index on a tie). Require the third singular value above
   max(Z.shape)*eps64*s_max and max(abs(P^T P-I)) <= 2e-12.
   A failed numeric check rejects this run; do not change k or numerical policy.
5. Apply this one shared 28 by 3 basis to all eight populations of that model.
   Append the two unchanged held values. The predictive feature width stays 26.

H fine-state queue alignment is the same declared physical aggregation as the
previous fixed observer. All original 240 effective fine coordinates and both
complete tracks remain in original artifacts; this stage does not pretend the
aligned 224 coordinates are the unaggregated fine state.

PCA maximizes raw state energy at this fixed rank. It need not preserve the
directions useful to a task. For any linear readout B, the discarded term is
Z(I-PP^T)B; its norm is bounded by the discarded-state operator norm times
the readout norm. Small state reconstruction error alone therefore cannot
guarantee small prediction error, especially if useful directions have small
state variance. No generalization or retention theorem is asserted.

## Parameter and cost comparison

Each PCA model learns 84 stored projection coefficients (orthonormal constraints
reduce freedom; the stored size is still fully charged) from unlabelled TRAIN.
The 26 by 4 head has 104 coefficients and 26 saved TRAIN RMS statistics.
The ordinary reservoir receives its own complete original state, the identical
4096 by 28 SVD policy, the same learned projection size and the same head rule.

There are eight basis SVD fits and eight new predictive head fits. The 16
previously sealed legacy/fixed heads are retained as references, not refitted.
They were trained on these exact labels using the same head objective.
Their earlier training cost remains part of lineage, not erased by reuse.
Legacy/fixed observers have no newly learned projection parameters, so this is
not claimed to be a comparison with identical total fitted-parameter counts.
The H-versus-ordinary PCA comparison is matched in information, projection/head
size and the algorithmic fitting policy; actual wall/kernel cost remains measured.

Record every SVD, reconstruction multiplication, feature projection, byte copy,
norm/check, head solve and target-informed diagnostic separately. Archive full
basis and feature bytes plus spectra. Reading those states is not free.
No new recurrent kernel steps or scientific populations occur in this TRAIN-only
stage, and the unresolved original launch's historical cost stays UNKNOWN.

## Sequential data access and fitting

First complete and seal all eight bases/features in a process that never reads
the target arrays or an oracle/future result. Its APIs accept state only.
Only a subsequent process may read TRAIN labels to fit the eight 104-parameter
heads using the unchanged TRAIN RMS floor=1e-12, ridge coefficient=1e-4 and
paired-view mesh coefficient=10, no intercept, no hyperparameter search.

After the basis seal, an optional fixed diagnostic projects the same TRAIN
targets into each of the eight 26-column PCA feature spans using the previous
rank cutoff. Those eight target-informed SVD/projections are charged as
supervised analysis. They do not choose P, k, channel scales or a head.
All eight candidates and diagnostic failures are retained; no future winner
selection, including dropping a failed seed, is permitted.

## Fresh future is a separate next protocol

No future suffix or new future seed is introduced in this TRAIN-only stage.
The previously exposed 930823/930827 future must not be read again or reused for
model/threshold selection. A later protocol must first fix new suffix seeds,
event bytes/domain and cold-consumption rule. It must preserve the complete
104-frame history at the TRAIN-end checkpoint and seal every basis/head before
generating the new independent suffix.

All legacy/fixed/PCA heads and the original frozen head must be evaluated on the
same new events and labels, at both dt views. Equal labels do not mean equal
compute cost. Numeric stability, old-capability retention and independent
Artifact/Dataset/CURRENT/ModelUpdate qualification remain distinct requirements.
No TRAIN success can authorize adoption; this stage is UNANCHORED and H utility
remains HOLD. Old clock evidence remains 5 observed + 1 UNKNOWN.
