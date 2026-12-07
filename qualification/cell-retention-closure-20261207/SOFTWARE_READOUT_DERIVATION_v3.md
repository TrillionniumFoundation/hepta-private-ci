# Frozen shared-basis readout: a necessary safe-reuse control

The first two real-feature experiments compared a fully plastic shared factor
with an isolated function. A failed shared optimizer is insufficient evidence
that extra independent capacity is necessary. The next frozen proposal holds
the previously learned basis `U` fixed and fits only the new context's readout
`v` and bias `b`.

Set `Z = X U` and `e = Z v + b - y`. For scalar mean squared error,

```text
gradient_v = 2 Zᵀ e / n
gradient_b = 2 sum(e) / n
H = 2 [Z, 1]ᵀ [Z, 1] / n
lambda_max(H) <= 2 (||Z||_F² + n) / n
```

Thus the predeclared initial rate `min(0.05, n / (2 (||Z||_F² + n)))` is a
conservative quadratic-descent step. The projection and trace calculation are
both charged. For rank `r`, the actual update performs `n*d*r` projection MAC,
`n*r` output MAC, and `n*r` gradient MAC. The full TRAIN guards remain additional
charged evaluations. The implementation reuses the projected features within
one gradient step; it does not claim to cache them across unrelated requests.

Holding `U` and every old `(v_i, b_i)` fixed proves that every old function
`x U v_i + b_i` is unchanged for every input, not merely for the retained data.
Tests must verify both the analytic gradient and actual byte preservation of
the old basis, heads and step counters, including checkpoint restoration.

For rank one and `t` contexts, safe reuse stores `d + 2t` parameter scalars,
whereas isolated rank-one functions store `t(d + 2)`. New inference capacity is
only two readout scalars per context. Array-copy and checkpoint storage are
separate implementation costs and remain measured; no dummy parameters are
added to the full linear monolith comparator.

The fixed-reuse arm and the adaptive/ordinary third proposal receive the same
public context and input features. Both adaptive and ordinary selection must
pay for all three alternatives. A cheaper retained representation would still
need useful predictive behavior; matching a failure-majority baseline is not
evidence of semantic competence or recursive self-improvement.
