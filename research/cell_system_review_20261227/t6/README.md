# T6: certified training-only backtracking for a tied policy

This is a distinct predeclared followup to the recorded T5 two-cycles. Read
`PROTOCOL.json` and `METHOD.md` before interpreting any output. T4 and T5
sources and results are unchanged. No production NDU or RSI claim is made.

New families: 276001–276024. Two arms, at most 48 native candidate proposals
per fit; rejection consumes the same budget. Old regression: all three T5
cycle families, using their saved training inputs, reported separately.
The complete study permits at most 4,896 scalar native calls and truthfully
records unused budgets after early termination.

`fixed_normalized` accepts every nonzero projected proposal. The adaptive
arm accepts only a strict training improvement certified by outward
intervals and the fixed Armijo-plus-1e-12 rule. It halves on rejection,
retains the current step after acceptance, and stops on an actual zero
update or rejection at the smallest Q32 step. There is no external hyperparameter tuning or use of assessment outcomes
to select parameters. The training-only backtracking line search is
predeclared, and every rejected candidate consumes the common budget.

## Freeze before execution

At preparation time only fixed mathematical checks and protocol validation
have run. No new family input or native call has been produced.
`SOURCE_LOCK.json` must be reviewed and committed remotely before any run.
The root agent supplies the actual freeze commit after publishing it.

After root confirmation, invoke the following with that actual SHA:

```sh
timeout --signal=TERM --kill-after=5s 300s python3 -B run_bounded.py /tmp/hepta-cell-222d/t6-local --freeze-commit ROOT_REVIEWED_FORTY_CHARACTER_SHA
```

The attempt directory must not already exist. The child enforces CPU 220 s,
wall 240 s, 1 GiB address space and 32 MiB per file. Save partial outputs on
failure; do not automatically rerun an unresolved native operation.

## Interpretation

The guarantee is strict improvement of the exact known training objective
defined by the stored binary64 constants, on accepted adaptive transitions.
It prevents cycles among accepted states. It does not prove that every
proposal improves, that the algorithm converges globally, or that the final
assessment result beats the fixed baseline. All rejected proposals, cost,
assessment losses and old-data reuse remain visible in the output.
