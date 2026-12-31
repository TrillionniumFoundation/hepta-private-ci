# Independent review of the linear-work renewal scan

Baseline: `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`. This is a read-only
mathematical, implementation and saved-receipt review. No model was rerun.

No blocking recurrence, adjoint-index or comparator-fairness defect was found.
The scope is the input-conditioned triangular renewal model and its complete
first derivative. This remains reverse-mode BP; linear execution work does
not supply semantic knowledge or remove representation learning.

Reviewed [scan.py](../../../tools/hcsn/linear_work_scan_20261228/scan.py),
[stem.py](../../../tools/hcsn/linear_work_scan_20261228/stem.py),
[qualify.py](../../../tools/hcsn/linear_work_scan_20261228/qualify.py),
[benchmark.py](../../../tools/hcsn/linear_work_scan_20261228/benchmark.py),
[evidence.py](../../../tools/hcsn/linear_work_scan_20261228/evidence.py),
[protocol](../scan/PROTOCOL.json), [limits](../scan/BENCHMARK_LIMITS.json),
[theory](../scan/THEORY.md) and the pinned direct-stem source.

## Recurrence and adjoint

All five coefficients of `compose(after, before)` have the correct temporal
order. Pair reduction yields the odd-indexed inclusive prefixes, then each
remaining even prefix uses its current map and the preceding pair prefix.
The unpaired final map is retained. Length one, length two, odd lengths and
non-power-of-two lengths are handled consistently. The composition count is
`C(n)=n-1+C(floor(n/2))`, `C(1)=0`, hence less than `2n`. Copies, allocator
traffic, kernel dispatch and device utilization remain real costs.

The adjoint is `lambda[t]=v[t]+A[t+1].T @ lambda[t+1]`. The code correctly
shifts the following coefficient matrix, appends a zero terminal matrix,
reverses time and swaps coordinates. The resulting triangular map has
diagonal `(da, db)` and off-diagonal `g`. Coefficient derivatives use the
previous physical states; initial-state derivatives use `A[0].T @ lambda[0]`.
Separate `None` output gradients are handled. First-order-only support is
declared and enforced with `once_differentiable`.

The coefficients must be independent of the previous state of this same
layer. This result does not cover the old three-state implicit solver or
arbitrary recurrent feedback. Floating-point reassociation is qualified
numerically, not bitwise or by a universal roundoff bound.

## Existing local evidence

The [local receipt](../scan/results/local_v1/QUALIFICATION.json) has 80 passing
checks. All eight recorded source hashes and the saved NPZ hash were rechecked
against the actual files and matched. This is identity verification, not a
fresh model execution. `benchmark.py` was created after that receipt and is
not one of those eight sources; the old receipt must retain that source scope.

The checks cover seven independent input gradients, physical channel
preparation, an independent directional finite difference, three-layer input
and parameter gradients, output/state agreement, chunked continuation,
different lengths, two dtypes and unused-output adjoints. The full-stem arms
have identical copied weights and objective. These are numerical fixtures,
not activity-recognition or large-scale training results.

## Timing fairness and limits

The arms share coefficients, initial states and loss weights; forward and
forward-plus-backward are timed separately. The common numerical reference
is outside timing. Cyclic ordering, warmups, all samples, all failures and a
completed-sample time cap are predeclared. Differing optimizers or convergence
paths are not mixed into the derivative comparison.

The CUDA allocation delta subtracts all already-live tensors, including the
common retained reference, rather than only inputs. This shared baseline does
not invalidate the relative comparison. The root was notified to describe it
as incremental allocated memory. Channel preparation, dense layers, whole-stem
training and optimizer memory remain outside the timer.

At this review point no GPU result was available. CPU development-smoke
timings are preliminary. Real-task quality, total training speed, energy,
checkpointed-BP comparisons and semantic ability remain separate questions.
