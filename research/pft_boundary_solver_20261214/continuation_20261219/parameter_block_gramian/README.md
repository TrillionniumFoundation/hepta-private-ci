# Parameter-block Gramian validation

This directory contains a self-contained Chinese derivation and six deterministic local numerical checks of the standard weighted minimum-norm / Gramian formulation.

- Read DERIVATION_ZH.md for feasibility, parameter-column versus data-row ownership, the Jacobian error bound, and the combined solver/nonlinear/installation residual bound.
- PROTOCOL.json fixes the seed, dimensions/scope, tolerances and claims before the recorded run.
- RESULTS.json records the actual six passing checks, source hashes, environment and 0.352332 seconds of local check time.
- The experiment uses synthetic arrays only. Physical workers and remote calls are both zero.
- INDEPENDENT_REVIEW.md records a separate static mathematical review, without claiming a second execution. Its timing-text comment is resolved: DERIVATION_ZH.md now reports the final 0.352332-second run.

To repeat into a new output file with an existing NumPy environment:

```sh
python3 -B check_parameter_block_gramian.py --output NEW_RESULTS.json
```

The output path must not already exist. This run is a mathematical consistency check, not a real-model or training-speed result. Real applications must supply justified Jacobian, assembly, curvature and forward-evaluation error bounds, or report measured residuals without a guarantee.

Formatting gate: `just` was initially absent from PATH. An existing task-owned binary then ran `just fmt` from codex-rs and exited 0; no changed Rust files needed formatting. No installation or PATH change was made. Tests were not repeated after formatting.
