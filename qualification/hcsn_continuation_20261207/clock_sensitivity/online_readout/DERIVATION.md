# Preserving a decoder while tracking a subspace

This is a new development hypothesis following the retained HCSN failures. It
does not revise any old confirmation, recover the missing sixth clock outcome,
or imply that the completed cold-state transport has improved a task.

The existing learner in `feedback_learning/learner_context.py` and `run.py`
updates two recurrent coordinates with a profiled, 104-coefficient TRAIN readout.
The new native bridge executes its frozen state and readout. The proposed online
readout experiment changes this learning rule, so it needs its own sealed input,
TRAIN/validation/confirmation split and complete compute ledger.

## Mechanism and a strict limitation

Let x be a column vector of the original 26 standardized features and W a
26-by-4 decoder, so prediction is W^T x. Keep its existing TRAIN scale and
output scaling. For an orthonormal U with k columns, z=U^T x and P=UU^T.
Use an Oja tangent G=xz^T-Uzz^T, followed by QR retraction of U+h*eta_U*G.
The physical learning interval h is explicit. A QR sign convention is required
for reproducible state bytes; no QR-derived rotation is applied to W.

For a labelled sample, e=W^T x-y, a projected normalized update is

    Delta W = -alpha * P x e^T / (x^T P x + epsilon).

Updating only U leaves W and every prediction exactly unchanged, apart from
unrelated numerical operations. This statement does not cover a labelled update.
For an old input a, its prediction changes by

    Delta prediction(a) = -alpha * e * (a^T P x)/(x^T P x + epsilon).

The cross-task inner product is a preregistered interference diagnostic, not an
assumed zero. If the old design X has full column rank, X Delta W=0 implies
Delta W=0. A nonzero linear update therefore cannot promise exact preservation
of all old predictions in that case. Numerical rank is only evidence at its
reported floating-point tolerance, not an exact rank theorem for measured data.

For the current sample, e_new=(1-alpha*q/(q+epsilon))*e, q=x^T P x>=0.
Thus 0<alpha<2 gives nonincrease of its squared residual, with strict decrease
only when q>0 and e is nonzero. This proves no heldout or cross-task benefit.

## Matched experiments, still to be frozen before execution

All HCSN and ordinary controls receive the same initial W, input information,
update times, labels and bounded compute allocation for each corresponding
model. Compare full-space normalized LMS, a fixed TRAIN subspace, and an online
Oja subspace. Keep all results. Do not select a favorable rank or rate after
seeing new evaluation labels. Count the U state and every QR as extra work;
26-by-4 decoder storage alone is not the full method cost.

First qualify an appendable event history without changing the old fixture-only
contract. Then separate no-label continuation, labelled new-task learning,
frozen old-task evaluation, and future-task evaluation. The existing 10% utility,
per-view 5% retention and 1e-4 mesh error rules remain visible. Exact protected
Memory parameter bytes are distinct from retaining Prediction task performance.

`train_rank.py` is a read-only preliminary diagnostic: baseline and selected
TRAIN features only, original scales, no encoder, fit, new population, heldout
read, rank selection, or changed model. It reports the full singular spectrum,
conventional numerical rank and participation ratio for 26 and 24 dimensions.

## Research source and adaptation boundary

Godin and Thivierge, *Manifold-constrained plasticity enables stable learning in
recurrent neural circuits*, PLOS Computational Biology (2026),
https://doi.org/10.1371/journal.pcbi.1014719, equations 7, 12 and 14, combines
Oja tracking with normalized decoder learning and a target-derived recurrent
feedback signal. Its tracked subspace is empirical activity structure; slow
drift and sufficiently small learning rates are assumptions. Our ambient-W
update is a retention-oriented adaptation, not a reproduction of that model or
evidence that HCSN benefits. No target feedback will be available at heldout
inference. Removing population means or low-variance directions can discard
predictive information, so neither is adopted silently.
