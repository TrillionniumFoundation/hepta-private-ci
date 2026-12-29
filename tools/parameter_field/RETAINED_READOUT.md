# Retained observations under fixed features

This numerical reference adds observations to an existing linear readout.
The earlier feature rows must remain in the same coordinates. The caller
provides the prior field, a matrix of retained features, new feature rows
and complete normalized finite log probabilities for the new rows.

```python
from tools.parameter_field.retained_readout import retained_readout

result = retained_readout(old_features, new_features, new_log_probs, prior=field)
updated = result.field
```

Let A be the earlier features, X the new features, W the prior field, and
C the projector that subtracts the outcome mean. Write P for the projector
onto the kernel of A. Set R = log(p) C − X Wᵀ C. For an update D preserving
the old logits we have A Dᵀ = 0, so Dᵀ = P Dᵀ. The minimum Frobenius norm
solution on the observable subspace is Dᵀ = (X P)⁺ R. Its columns lie in the
range of P because the right singular vectors with nonzero singular values
belong to that range. Their coefficients are fixed by least squares. All
orthogonal components increase the norm without improving fit. Since R is
centered, the common output row is unchanged. Exact fit is possible if and
only if R belongs columnwise to the range of X P.

The float64 implementation uses numerical ranks, checks finite values and
tests the returned field on both designs. The old raw logits and common row
mean use absolute tolerances. New centered logits have absolute and relative
tolerances. A conflict raises ObservationMismatchError and leaves the prior
array untouched. If retained rows already span the feature space, only a
compatible no-op can pass. Discarded directions and floating point effects
may prevent acceptance of a mathematically consistent fit.

The routine requires the retained feature matrix. Its SVD and the new
projection may be expensive. Old logit checks use at most 32 rows per block.
Memory still includes the full readout, the observations and the thin SVD
factors. There is no guarantee about unseen inputs, a changing backbone,
downstream quality, training speed, activation or distributed agreement.

Run the two readout test modules from the repository root.

```sh
python3 -m unittest tools.parameter_field.test_observable_readout tools.parameter_field.test_retained_readout
```
