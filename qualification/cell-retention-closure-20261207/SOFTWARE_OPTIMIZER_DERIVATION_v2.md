# TRAIN-only optimization and interference rules

For a direct linear head with bias, let `Z = [X, 1]` and
`L(theta) = ||Z theta - y||² / n`. Its Hessian is
`H = 2 Zᵀ Z / n`, so its largest eigenvalue is at most
`2 ||Z||_F² / n`. A step

```text
eta <= n / (2 (sum(X**2) + n))
```

therefore lies within the usual sufficient quadratic-descent interval. This is
a conservative training-data bound, not a measured optimum. The frozen v2 rule
also caps it at 0.05. Bias contributes the explicit `+n`; omitting it would not
bound the augmented linear head. The trace dot-product is charged to the same
budget as training. Private rank-one function-space updates realize exactly
this direct linear step, followed by the canonical factor lift.

This bound does not apply globally to simultaneous bilinear factor updates.
Those retain the declared initial ceiling and backtracking. Every candidate is
now evaluated on all admitted TRAIN contexts. Acceptance requires current-task
descent, joint macro descent, and an explicit per-old-context bound relative to
the phase-start TRAIN loss. All rejected candidate computations remain charged.
The guard limits observed training interference; it is not a proof about
development or unseen tasks.

For the ordinary dual-ridge reference, fit centering and optional standardization
only on the current training fold. With transformed features `Z`, centered labels
`yc`, and positive declared ridge `lambda`, solve

```text
(Z Zᵀ + lambda I) alpha = yc
wz = Zᵀ alpha
wx = wz / scale
b = mean(y) - mean(X) wx
```

The resulting raw-feature head uses `X wx + b`. This is algebraically the primal
ridge solution with an unpenalized intercept, while the actual linear system has
only as many rows as the training set. The experiment has 20 rows and 1,024
features per context. Complete TRAIN source groups are held out when choosing
the normalization and ridge; development labels do not enter those choices.
The reference receives the same public context and full input features as the
other models. Means/scales and every rejected fold fit are retained and charged;
folding normalization into the head does not rewrite the foundation encoder's
eight-field identity.

These are manual algorithm repairs and conventional optimization controls.
Neither a lower training cost nor a retained old function establishes improved
semantic verification, useful action, an architectural advantage over ordinary
models, or recursive self-improvement.
