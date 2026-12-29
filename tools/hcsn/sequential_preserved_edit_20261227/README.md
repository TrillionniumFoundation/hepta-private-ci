# Sequential preserved edits for the existing moving implicit cell

This module adds history retention and transactional admission to the existing
[known-target inverse](../fixed_upper_moving_implicit_edit_20261222/README.md).
It reuses the same `MovingImplicit` dynamics and `prepare_targets`; it does not
introduce another neuron model or infer useful hidden targets from labels.

## The conditional local problem

Let feature rows, including an intercept, form `X`; let retained feature rows
form `K`; and let `D` be the drive/logit targets recovered by the existing
margin/Risk inverse. With the existing weights `Theta0`, choose an orthonormal
basis `Q` of the null space of `K` and solve

\[
A=XQ,\quad R=D-X\Theta_0,\qquad
B_*=(A^TA+\lambda I)^{-1}A^TR,\quad
\Delta\Theta=QB_*.
\]

The code solves the augmented least-squares system and forms no inverse.
This minimizes `||X Delta - R||_F^2 + lambda ||Delta||_F^2` subject to
`K Delta = 0` in real arithmetic. Full rank `K` permits only a zero update.
An SVD projection separately measures the incompatible part of `R`; conflicting
anchors and insufficient retained-subspace capacity are rejected. Positive
ridge leaves bias, so actual control and observation residuals are checked.
A finite trust-radius gate rejects oversized proposals without clipping them.

Floating-point SVD uses a reported relative threshold. An explicitly larger
`rank_rtol` selects an approximate null space, so `K Q` need not vanish.
The actual `||K Delta||_F` is always recorded and independently checked at
admission. The leakage bound is `||K Delta||_F <= ||K Q||_2 ||B||_F`.
Neither numerical rank nor the residual checks constitute an interval proof.

## Admission and versions

`AtomicEditor` owns an immutable state containing weights, retained designs,
and a monotonically increasing version. `propose` performs the existing strict
one-step reachability inverse, projected fit and feasibility checks. It calls
no neuron step or VJP. It never changes the model.

`accept` checks the exact source hashes, operator signature, original state
version, feature/evaluator version strings, and supplied anchor arrays. It
also requires the exact candidate issued by this editor, unchanged issued
weights, and an independently recomputed update norm within the original
trust radius. Candidate diagnostics cannot override that radius. At most
32 proposals are pending by default; `discard(candidate)` releases an unused
proposal, and successful admission clears all pending proposals. It checks
retained affine leakage, runs actual neuron anchor steps, and invokes
`evaluator(theta)` on both old and proposed weights. The evaluator returns
`Evaluation(loss, retained, steps)`: the task loss, a nonempty fixed retained
trajectory vector, and the actual positive forward-step count. Both losses
must be finite; the task must improve and retained replay drift must stay
within the declared budgets. Only then does a lock-protected state replacement
commit the weights and append the successful feature rows to history.

Rejections and exceptions leave the state object unchanged. Reused writable
evaluator buffers are snapshotted before evaluating the candidate. The
transaction is atomic inside this process; it is not a persistent model store.
Version strings are caller-owned contracts. They do not prove an external
encoder or evaluator is correct. Changing an encoder, physics, feature arrays,
old states, or evaluation pipeline requires a new proposal and valid contract.

`rollout` advances the actual implicit cell for every step. When given
`feature_fn(input_row, current_state)`, it recomputes features from each actual
state. Retained affine actions at old anchors alone do not imply preservation
under changed feature maps or untested trajectories.

## Qualification

The nine behavioral tests cover three successful sequential edits, exhaustion
of retained-subspace capacity, incompatible and unreachable targets, trust
radius rejection, approximate-nullspace leakage, actual replay rejection,
stale versions/sources/features/states, evaluator failure, buffer aliasing and
state-dependent feature replay, and redundant retained rows. The SVD avoids
an unnecessary square left factor when there are more retained rows than
features. They are deterministic synthetic tests on the
existing dynamics, with zero real-data examples. They establish local behavior
and transaction semantics, not multimodal generalization or a speed advantage.

Run once into a fresh destination:

```sh
OPENBLAS_NUM_THREADS=1 python3 tools/hcsn/sequential_preserved_edit_20261227/qualify.py \
  --output /tmp/hcsn-sequential-preserved-qualification.json
```

The retained [QUALIFICATION.json](QUALIFICATION.json) contains actual errors,
replay decisions, environment details, source hashes and the complete test log.
The [initial receipt](QUALIFICATION_initial.json) is retained from before the
memory allocation refinement and redundant-row regression were added.
Historical ridge/RLS, CE/Newton and forward-feedback evidence is unchanged.

The [2026-12-28 review](../../../research/hcsn_rollover_review_20261228/TRAINING_AND_BASELINES_ZH.md)
adds three regressions for replaced candidates, altered candidate fields and
bounded proposal retention. Its separate current receipt records 12 passing
tests; the nine-test historical receipt above remains unchanged. A second
admission review additionally checks the issued contract after each evaluator
callback and commits the exact internally retained weight snapshot. Its
separate `_ADMISSION_V2` receipts record 14 behavioral tests and the supervised
and temporal callers. Replacing or discarding a candidate during either
callback now rejects admission without committing unreviewed weights.
