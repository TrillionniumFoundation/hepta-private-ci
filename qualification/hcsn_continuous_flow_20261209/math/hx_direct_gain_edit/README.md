# Direct edit of a linear boundary controller and both normalized gains

This finite mathematical implementation solves a strictly convex quadratic
program for all linear controller coefficients, its bias and two normalized
feedback gains, **when internal boundary targets are supplied**. It then
evaluates the edited cell's actual implicit fixed point through the frozen
HX external-cost interface. It does not discover internal targets from final
labels, use an unfrozen Torch network, or establish a training-speed advantage.

Read `PROTOCOL.md` and `ROSTER.json`. Positive ridge regularization covers
both the constant column and normalized gains; raw softmax logits are only
an exported coordinate representation. All source pins and the independent
full KKT oracle must be reviewed and frozen before the first run.

The public math-root layout uses this package beside `hx_cost_boundary/`
and the numerical sources pinned by that frozen dependency. The planned entry
after review is `python hx_direct_gain_edit/qualify.py --output RESULT.json`.
Results are create-only, including any failed first run. No numerical pass
is asserted by this pre-execution README.
