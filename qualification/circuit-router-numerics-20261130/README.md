# Frozen Circuit router numerical refusal

Source parent: `48ad021075fbd44663a8166468a151fc28359ed3` (#7559).
This parent is the composed native readout/Circuit research candidate, not main.

## Observed failure

The frozen router validated individual coefficients as finite FP64 values but
did not validate the dot product used for graph selection. Finite weights with
magnitude `1.7e308` and an ordinary `blue red` prompt produced an infinite score.
The public bundle `Predictor` continued into its Cell generation path. A
nonfinite score also cannot be represented by the canonical JSON trace format.

The cold loader separately accepted boolean and numeric-string coefficients
through NumPy conversion. Inference used a different implicit dtype conversion;
thus a loader pass did not establish the numeric contract used by `route`.
An integer outside FP64 range escaped as `OverflowError` during construction.

## Change

Require the bounded coefficient matrix to contain only Python integers/floats,
check its FP64 conversion and finite values, and use the same explicit FP64
conversion during inference. Reject nonfinite dot-product scores before graph
selection or downstream generation. No numeric clipping, fallback graph,
objective, decision threshold, training budget or qualification gate changes.

The existing source-bound execution identities continue to apply. An old pinned
bundle/state is not silently rebound to the changed runtime.

## Actual validation

The three new test methods use original pinned model files, actual numerical
router fitting and the public `load_predictor`/`predict` path. Providers are
explicitly scripted engineering fixtures; these tests perform no neural forward.

- Original source: one method passed; four subcases failed and one raised an
  unexpected `OverflowError`. Both positive and negative overflow were accepted.
- Fixed source: 28 methods passed in 26.320 seconds. This includes the three new
  methods plus original router, online append, router merge and bundle merge
  controls. Both overflow cases now yield zero additional Cell generations;
  invalid coefficient types fail before model construction.
- Large finite scores, integer coefficients, deterministic tie selection and
  canonical trace serialization remain usable. Existing independent least
  squares, non-IID merge, cold append, original Predictor and mutation controls
  passed in the same scoped run.
- Original `just fmt` and scoped `just fmt --check` exited zero. Production bytes
  are identical to the tested bytes; test formatting preserves the exact AST.
  No test was rerun after formatting, as required by `AGENTS.md`.

`EXECUTION.tar.gz` contains complete original failing/passing outputs, timings,
commands, tested source bytes and formatting identities. All seven data members
were reopened and checked against the eighth member, `MANIFEST.json`.
`OBSERVATION.json` binds the archive and all observed source/runtime identities.

This is a numerical execution repair, not evidence of learned topology quality,
independent-user improvement, BP speed superiority, production adoption,
FinalUse, or useful-work settlement. Exact published-head hosted checks and
unrelated full-workspace/platform gates remain separate.
