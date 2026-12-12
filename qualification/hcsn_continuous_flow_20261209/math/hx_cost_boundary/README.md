# Local HX cost-to-boundary reference

This isolated module freezes the original financial boundary/cash-flow model
and solves only an explicitly bracketed neural intervention threshold. Read
`PROTOCOL.md` before interpreting the qualification. The global external-cost
phase theorem is not part of this numerical coverage.

The two contracts are separate:

- `FrozenCostCell.stationary(K, x=x, times=times)` uses the same external K in
  every future episode. It returns the neural threshold, optimal value,
  discounted total events, their cost derivatives and optional same-generator
  firing flow/count with both threshold-motion paths.
- `FrozenCostCell.current_episode(K, next_continuation=Q_next, x=x)` changes
  only the present episode cost, holding its future continuation separately
  fixed. It returns the current value and first-event discount. It rejects
  a future-activity request.

The financial model and its nine parameters are frozen in this version.
The returned derivatives concern cost, the supplied future continuation where
applicable, and the displayed state derivative. No production or task-quality
integration is claimed.

## Reproduce

Use a math-root layout containing this directory and the frozen source files
named in `SOURCE_MANIFEST.json`. Install Python 3, NumPy, SciPy and mpmath.
The manifest records relative paths from that math root.

Run from the math root with the actual frozen manifest SHA256:

```bash
python hx_cost_boundary/qualify.py --expected-manifest-sha MANIFEST_SHA256
```

The first execution writes `result_v1.json` and `result_v1_summary.json`
create-only. A source or protocol change requires a new versioned identity;
do not overwrite failed results. The qualifier exits nonzero on failed
gates, unexpected exceptions, missing roster rows, failed negative controls
or failed domain rejections.

## Numerical derivative scope

The candidate uses the frozen smooth full-finite-maturity equity primitive
for positive log-state. It uses an explicit cancellation-resistant ODE
extension for negative log-state. The second derivative is an exact-model
ODE primitive whose finite-domain numerical accuracy is separately checked;
it is not claimed to be literal AD through every pricing implementation
branch. The cost inverse is bracketed and its derivative is analytic implicit
differentiation. The oracle independently uses the 80-digit original closed
resolvent and high-precision differences through re-solved costs.

A collar around x=c explicitly refuses the risk cost derivative, while
reporting its two one-sided traces. The value derivative is smooth there.
This does not turn the event-count kink into a C1 activation function.

