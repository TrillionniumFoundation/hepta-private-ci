# Fixed-direction preservation interval reference

This component computes a feasible alpha interval for a frozen feature/head
model. It is a **floating-point diagnostic**, not a model-quality result,
strict rounding certificate, alpha optimizer, or new training method.
It addresses the constraint-construction part of the earlier preservation
failure; the original failed gate and unknown Newton final remain unchanged.

## API

```python
from preservation_interval import preservation_interval

result = preservation_interval(
    hidden=[[1.0]],
    parent_logits=[[2.0, 0.0]],
    writable_classes=[1],
    direction=[[2.0]],
    epsilon=0.0,
    tau=1.0,
)
assert result["interval"] == [0.0, 0.5]
```

- hidden has shape (rows, features).
- parent_logits has shape (rows, full vocabulary), including nonwritable
  competitors. Values are interpreted after conversion to binary64.
- writable_classes is an integer vector with distinct valid class indices;
  its supplied order is preserved.
- direction has shape (features, len(writable_classes)). It is the actual
  dense head direction Delta0 in that class order. Other columns are zero,
  including the winner column when the winner is nonwritable. No latent
  coefficient norm or assumed orthonormal basis is used.
- epsilon is nonnegative and tau is strictly positive. Each is a scalar or
  one value per row. The caller must supply fixed budgets valid throughout
  alpha in [0,1], not measurements valid for only one installed candidate.

The function intersects, for every row and competitor j != c,

```
a * alpha <= b
 a = h @ (delta0_j - delta0_c)
 b = parent_logits[c] - parent_logits[j] - 2*epsilon - tau
```

Positive a gives an upper bound; negative a gives a lower bound. Zero a
requires b >= 0. Negative b is never clipped to zero. A negative budget may
still be feasible when the direction increases the winner margin.

All nonwritable competitors have the same action coefficient. With the
uniform per-row error/margin budgets accepted by this API, they are exactly
represented by their largest parent logit, **excluding c itself**. Losing
classes may tie; a parent winner tie is rejected. Empty writable sets and
single-class vocabularies have explicit behavior. A zero hidden row uses
the constant constraints directly, without division by its norm.

## Output and numerical scope

The result contains the numeric interval (or None), active lower/upper and
constant-tight constraints, represented competitor counts, infeasibility
witnesses, and endpoint slack diagnostics. Domain endpoints are themselves
identified as constraints. An incompatible intersection is an ordinary
infeasible result; invalid shape/classes/ties or nonfinite/unresolved
arithmetic raises PreservationRejection.

No near-zero slope tolerance is used. A compensated budget sum reduces
cancellation. When a quotient endpoint has negative recomputed slack, the
implementation moves it up to four binary64 values inward. It then checks
both final endpoints. Arithmetic it cannot resolve is rejected. This can
shrink the numeric interval and is **not** directed rounding or a proof that
the real maximal feasible interval has been recovered.

In particular, a=10 and b=1 can return upper=0.1 and computed slack zero,
although the exact binary64 number 0.1 is slightly greater than real 1/10.
The multiplication in the slack calculation has already rounded. A dedicated
Fraction regression retains this limitation. Dot-product error, input
conversion, total forward/installation error and the caller's epsilon bound
are not certified. A genuine enclosure needs additional arithmetic bounds.

The code computes no CE objective and chooses no optimal alpha. A later,
separately frozen solver can optimize on the interval with the appropriate
acceptance checks. A new physical installation needs its own error budget;
the old full-direction installation error cannot automatically be reused
for an interpolated and re-rounded weight update.

## Validation and provenance

Run from this directory:

```sh
python -m unittest -v test_preservation_interval.py
```

Tests independently enumerate the complete vocabulary in Fraction arithmetic
for 96 fixed, small dyadic examples. They also cover both bound signs,
negative budgets, zero slopes, a singleton/intersecting interval, nonwritable
winner exclusion, losing-class ties, nonfinite/shape/class rejections,
overflow, tiny slopes, and strict tau lost by rounded budget construction.
Endpoint diagnostics are tested without upgrading them into certificates.
The test receipt binds exact source/test/README hashes before and after its
run and records the earlier failed invocation and development pass.

All fixtures are synthetic local arrays. No NPZ, remote host, original final
panel, model loading, model quality evaluation or historical job replay is
part of this component or its test command. Earlier SSH cache readback
failures remain unresolved by these local tests. HIA and distributed runtime
admission, preservation on new held-out data, and end-to-end efficiency
remain separate acceptance gates.
