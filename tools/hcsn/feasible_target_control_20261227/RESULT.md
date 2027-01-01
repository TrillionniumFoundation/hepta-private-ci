# One fixed feasible-target trial: total SSE fell, Risk SSE rose

The sole prespecified execution completed with **24/24 procedural and numerical
checks passing**. The six stored shared parameters, four free coordinates,
two-dimensional inputs, 64 times and eight-update budget were unchanged from
the parent configuration. No target or optimizer setting was tuned again after the
outcome. The reviewed source files remain byte-identical to the 15 identities
recorded in the result.

Evidence: [QUALIFICATION.json](results/prespecified/QUALIFICATION.json),
[TRAJECTORIES.npz](results/prespecified/TRAJECTORIES.npz),
[PROTOCOL.json](PROTOCOL.json) and [THEORY.md](THEORY.md).

## Per-channel outcome

| Actual free-run squared error, summed over 64 times | Before | After | Relative change |
| --- | ---: | ---: | ---: |
| Margin | 3.894749886307322 | 0.2217170475898986 | -94.3073% |
| Risk | 0.04042437282291203 | 0.07134230691899539 | **+76.4834%** |
| Total | 3.935174259130234 | 0.2930593545088940 | -92.5528% |

All eight proposed updates were accepted at the first candidate, `alpha=1`.
Every reduced output Jacobian had resolved numerical rank four; its condition
number ranged from approximately 104.3893 to 118.9842. Total SSE decreased at
each accepted update. The aggregate decrease is not evidence of improvement in
both channels. The saved record reports the Risk deterioration without changing
the objective, target or budget.

The fixed zero-input retained trajectory was independently replayed for 16 steps
before and after fitting. Its maximum state drift and raw action leakage were
both exactly zero in the recorded binary64 computation. This retention statement
applies to that input/control constraint, not arbitrary other trajectories.

## What physical feasibility establishes

The explicit per-time inverse controls were freely replayed from the original
initial state, with each step consuming the preceding **solved** state. Maximum
state error and output error against the planned trajectory were both
`3.3306690738754696e-16`; maximum equation residual was
`1.1102230246251565e-16`. The smallest strict endpoint reachability gap was
`0.030724638264068238`, and the smallest Risk gap to the static geometry image
endpoints at the target margin was `0.02205931813445014`.

Thus the construction supplies both the analytic finite per-time realization
and a successful numerical free replay. The target no longer has the static
geometry infeasibility diagnosed in the earlier task. The earlier task and its
results remain intact.

## What shared-control fitting does not establish

The retained affine control design is `128 by 4`. Its numerical rank was four
and its condition number was `1.599341847917164`. The least-squares distance of
the required raw control increment from that design's image was:

| Raw-control diagnostic | Value |
| --- | ---: |
| Combined residual L2 norm | 3.4884349795563407 |
| Drive residual L2 norm | 0.43144056717859586 |
| Boundary-logit residual L2 norm | 3.461652444077085 |
| Largest absolute residual coordinate | 0.8044509066985431 |
| Scaled normal-equation residual | 2.214718717835886e-16 |

The diagnostic solution was not used to initialize or update the trained model.
These are ordinary floating-point range diagnostics. They are not an output-SSE
lower bound, an exact nonmembership proof or a global optimization result.

The theory identifies the relevant exact condition: with this identity head,
injective margin/Risk geometry and fixed initial state, exact zero SSE would
force the unique prescribed physical states and per-time raw controls. Exact
membership of those controls in the retained shared design image is therefore
necessary and sufficient for zero SSE. This exact statement and the numerical
residual have different evidential strength.

Risk error increased even after removing the old target's pointwise
infeasibility. This shows that pointwise infeasibility is not necessary for such
a channel trade-off. The present trial does not isolate how much of the outcome
comes from the aggregate loss, restricted shared controls, conditioning or the
local optimizer. It provides no basis to assign the entire trade-off to one of
those causes.

## Recorded work

| Work | Fitting only | Complete experiment |
| --- | ---: | ---: |
| Free/linearized sequence passes | 17 | 20 |
| Completed implicit steps | 1,088 | 1,184 |
| Successful-step root function evaluations | 12,771 | 13,896 |
| Local forward Jacobians | 512 | 512 |
| Tangent column steps | 3,072 | 3,072 |
| Explicit SVD calls | 16 | 17 |
| Least-squares solves | 8 | 9 |
| Cell pullback/VJP calls | 0 | 0 |

The complete experiment also includes four model cost inversions with 48
cost-excess evaluations, 18,024 phase-channel calls, and 128 separately counted
geometry endpoint evaluations. The 18,024 phase calls already include the 64
analytic target calls. No steps failed, so the successful-step root total has no
unknown failed-step contribution in this execution. All candidate replay costs
are included. The stored wall time is an implementation observation, not a speed
comparison.

This remains analytic derivative-based forward-mode/Gauss-Newton optimization
on one synthetic task. Zero VJP calls do not mean gradient-free training. No
generalization, real-data, spiking-quality, multimodal or runtime superiority
claim follows.

## Frozen evidence identities

- `QUALIFICATION.json`: `38f4adc67f3dd7b2491653cd07e79239c9ad080a425b6ab16351c8efbe846870`
- `TRAJECTORIES.npz`: `870c54123b1d07c0e47bd5bf419d7cfa2d7716d6d73293f837f78cedd85357d6`

This result note was written after the single run. It is not substituted for the
prespecified files or their identities in the result record.
