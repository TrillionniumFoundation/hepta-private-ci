# Field-space SPD control bridge

This reference implementation connects the current Parameter Field Theory
Riccati action equation to a symmetric positive definite small system. It
accepts positive effort, positive semidefinite field curvature, and arbitrary
affine right-hand sides, including components outside the curvature range.
It is a NumPy reference, with no claim of native HIA execution.

For a field map `D = [D_1 ... D_s]`, each column owner contributes
`G_i = D_i @ D_i.T`. Factor the positive range of `sum(G_i) = U Λ U.T`:

```
R = U sqrt(Λ)
X = U / sqrt(Λ)
S = a I + R.T P R
dual = X solve(S, R.T q)
u_i = -D_i.T dual
```

The original action Hessian is `a I + D.T P D`. The implementation does not
construct it. The frequently used alternative `a I + P D D.T` is generally
nonsymmetric and cannot be passed directly to Cholesky.

Every RHS must pass both the original action gradient residual and a relative
action error bound. Rank truncation alone never establishes acceptance.
The residual is recomputed with the untruncated owner matrices. Bounds use
floating point arithmetic and are diagnostics, not rigorous interval bounds.
Riccati values use the implemented closed-loop policy, retaining affine
drift and covariance contributions. Nonfinite intermediate values are rejected.

## Verification

Requires Python 3 and NumPy. From this directory:

```
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -v test_field_spd.py
```

Nine tests include 27 dense-reference cases with three owner partitions,
singular curvature and action maps, a nonzero affine term in the curvature
nullspace, harmful rank truncation, noncommuting field matrices, complete
Bellman values with drift and noise, and overflow rejection.

`run_archive.py` additionally compares complete P/ell/constant/K/v arrays
against the fixed GPT-2 and Pythia-70M feature-adapter archives from
`hepta-papers` commit `9c214f2933d48e2bddb15534040437ea9d6b1990`.
It lifts each archived two-coordinate control basis to all 116 adapter
parameters and tests 1/2/4/8 column partitions over all ten stages. Inputs
remain in their original private repository; aggregate results and immutable
input identities may be published here.

This replay covers the archive's two fields, identity observation cost and
constant target. It does not qualify a four-field momentum controller, full
backbone training, novel corpus generalization, physical peer communication,
end-to-end speedup, or the retired Newton final evaluation.

## Actual frozen Colab result

The frozen bundle ran once through HeptaRuntime's Colab adapter on a CPU
runtime, Python 3.13.18 and NumPy 2.4.6. All nine tests passed. All 40 stage
solves (120 RHS) passed; maximum original relative gradient was
6.755913835676162e-16 and the maximum absolute deviation of complete stored
policy/value arrays was 2.6645352591003757e-15.

See [aggregate results](COLAB_AGGREGATE.json), [initial execution and resource
receipt](COLAB_RECEIPT_INITIAL.json), and [frozen protocol](PROTOCOL.md).
Execution stopped and the complete result artifact was read back with its
original hash. The initial whole-runtime release was refused because only
the dedicated kernel belongs to this task; the shared runtime is preserved.
Any subsequent kernel-only cleanup has its own receipt and does not alter
the numerical execution evidence. Payload times omit orchestration and
transport, and do not establish training speedup.

## Physical owners and resource lifecycle

The separately frozen [two-owner experiment](../two_owner_replay/README.zh-CN.md)
completed actual Gram and action computations on two physical hosts. It checks
ten archived stages and thirty global RHS using the actual returned actions.
It reuses frozen next-step value matrices; it is not a distributed backward
recursion or new model-quality experiment. Its transfer accounting includes
the action vectors returned for independent verification.

[COLAB_RECEIPT.json](COLAB_RECEIPT.json) retains the latest resource observations
without rewriting the original execution result. The last confirmed dedicated
kernel observation was idle with one unidentified client connection. No DELETE
was submitted. A later read-only lifecycle probe has an unresolved original
launch identity after SSH deadlines; it was not replayed under a new key.

The [independently reviewed cleanup helper](KERNEL_CLEANUP_INDEPENDENT_REVIEW.md)
passes 22 local mock tests and preserves monotone no-replay state. The earlier
live inspection binds an older source and plan. The new source is not live
qualified, and correctly rejects the old plan's source hash. Source repair and
actual resource release are separate outcomes.

## Observed states and time-varying targets

`observed_riccati.py` extends the cost contract to supplied rectangular,
time-varying observation matrices and targets, with per-step effort, drift
and noise. In a four-state loss/momentum model, `E=[I,0]` charges only the loss
coordinates while retaining optimizer-state dynamics. It explicitly rejects
complex inputs and nonfinite or underflowed effort products. The original
`field_spd.py` remains byte-identical to the frozen cloud/owner source.

Nine adapter tests pass. An independent full-horizon equality-constrained
oracle checked 80 policy/value components; a correlated-noise finite tree
checked the complete noise constant. A separately frozen check constructed
four-state linear models from the original archive using the manuscript's
augmentation formula. Two datasets, two declared target trajectories, and
1/2/4/8 owners give 80 stage solves and 400 RHS. All complete policy/value
components match the original full 116-dimensional dense reference, with
maximum gain absolute difference 7.105427357601002e-15.

See [independent review](OBSERVED_RICCATI_REVIEW.md),
[frozen protocol](OBSERVED_RICCATI_CHECK_PROTOCOL.json), and
[complete aggregate results](OBSERVED_RICCATI_CHECK_RESULT.json).
These are newly constructed linear models from previously observed arrays,
not a replay of original nonlinear field4 training or a new quality test.

## Fixed-head preservation constraints

[PRESERVATION_CONSTRAINTS.md](PRESERVATION_CONSTRAINTS.md) derives full-vocabulary
winner-margin halfspaces with a fixed total-error budget. The separate
`preservation_interval.py` implements their intersection along one fixed head
direction. Nonwritable competitors are compressed only by the exact shared
coefficient rule; the parent's own winner is excluded. Signed lower bounds,
negative budgets, ties and infeasible intersections retain explicit outcomes.

The [21-test receipt](PRESERVATION_INTERVAL_TEST_RECEIPT.json) includes 96 exact
Fraction full-vocabulary comparisons. The [independent review](PRESERVATION_INTERVAL_REVIEW.md)
also retains a binary64 endpoint example where zero rounded slack is not an
exact-real margin guarantee. The API reports floating-point diagnostics,
performs no CE optimization, and makes no new quality claim. See the
[API and numerical limits](PRESERVATION_INTERVAL_README.md). Access to the
original calibration cache remains unresolved after SSH deadlines.
