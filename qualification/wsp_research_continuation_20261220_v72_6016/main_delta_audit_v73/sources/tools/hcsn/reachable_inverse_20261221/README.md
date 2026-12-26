# Reachable inverse-force v3

This is an explicitly adaptive continuation after the [v2 fit-target infeasibility result](../inverse_force_20261221/RESULT_REPORT.md). It adds a common scalar contraction per example before the unchanged four candidate scales. It does not alter or overwrite v2. At initial handoff, this directory contains a frozen protocol and source for review; no v3 model execution has occurred.

The target uses the analytic output CE derivative and a fixed-head solve. Neither this new worker nor the sealed v2 inverse worker imports body BP/JVP. Feasible target trajectories alone do not establish that the 32 shared effective coefficients can realize those targets. The original positive-gain regression and fresh free-fit acceptance remain necessary.

## Source roles

| File | Role |
|---|---|
| `PROTOCOL.json` | All fixed settings, v2 source hashes, adaptive history and baseline reference |
| `METHOD.md` | Signed-bound derivation, relative half-slack, retained CE direction, numerical scope |
| `reachability.rs` | Retained original forward, 320 signed q constraints per example, common beta and four-scale boundary arithmetic verification |
| `reachable_targets.py` | Original uncapped head direction and cap metadata; actual beta-adjusted target CE and descent-bound diagnostics |
| `run_reachable_inverse.py` | Input/source identity checks, worker receipts, unchanged fit-only candidate selection and one final development evaluation |
| `HISTORY.md` | Why v3 differs from v2; no claim of an original independent experiment |

The new owner imports only `effective_coefficients` and `fit_coefficients` from the sealed v2 `force_solver.py`. It calls the sealed v2 worker for `inspect`, `features`, `collocate`, `patch` and `evaluate`. All five sealed source identities in the protocol must match before any model work. Both executable hashes and the current source hashes are recorded separately.

## Reproducible execution after review

Run from the repository root. The commands below are instructions for the executor; this README does not imply they have been executed. The first binary must use the same source hierarchy as the frozen v2 implementation. The second is the new forward-only reachability worker.

```bash
rustc --edition 2024 -O tools/hcsn/inverse_force_20261221/inverse_force.rs -o /tmp/hcsn_v2_inverse_worker
rustc --edition 2024 -O tools/hcsn/reachable_inverse_20261221/reachability.rs -o /tmp/hcsn_v3_reachability
python tools/hcsn/reachable_inverse_20261221/run_reachable_inverse.py \
  --worker /tmp/hcsn_v2_inverse_worker \
  --reachability-worker /tmp/hcsn_v3_reachability \
  --fixtures codex-rs/hepta-neuron/fixtures/hcsn_qvi \
  --fit-inputs /absolute/path/to/fit_inputs.bin \
  --protocol tools/hcsn/reachable_inverse_20261221/PROTOCOL.json \
  --output /absolute/path/to/new_empty_v3_output
```

The fit input is the restored original 5999-example training split, SHA256 `02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b`. Restore it with [RESTORE_TRAINING_INPUTS.md](../qvi_sensitivity_20261221/RESTORE_TRAINING_INPUTS.md) and its companion script. The fixture directory must contain the raw model and frozen 1495-example development input with the protocol hashes. No official test input is needed or allowed by this protocol.

The unchanged 32-raw SGD baseline is referenced from the completed v2 archive, SHA256 `fb59a7aa13244c79c9b1281063090a52ff76f00eeae32cf9681a122eaca5d113`. Do not rerun it as part of v3. It is a fixed-gradient-query reference, not an equal-time or equal-geometry benchmark.

## Receipts and scope of the checks

Each round saves `HEAD_TARGETS.json` with the uncapped direction and cap factor, `capped_feature_displacements.csv`, native `REACHABILITY.json`, and the beta-adjusted `reachable_feature_displacements.csv`. The native file records every completed example's beta, tightest signed constraint, original q range, and actual q margins for the four scales. An invalid original q or failed adjusted arithmetic creates a structured round rejection with all known partial work; there is no clipping, positive beta floor or hidden smaller-beta retry.

`FEATURE_TARGETS.json` is written after a successful reachability stage. Its `alpha` is `cap * beta * scale`, while actual CE is computed from the serialized adjusted target vector. It records zero beta/target counts and rounding discrepancy, so a vanishing direction cannot be reported as positive progress. These are floating point diagnostics, not rigorous interval bounds or autonomous-body guarantees.

All candidate `COLLOCATION.json`, `REGRESSION.json`, free-fit evaluations, model patches and rejections are preserved. Candidate selection still requires CE below the current fit CE by more than `1e-10` and no reduction in correct count. The original raw effective coefficient anchor remains fixed across rounds. At most three rounds are accepted; a round with no acceptable candidate ends selection. Final development is evaluated once, with no development-driven candidate choice.

The new counters are `reachability_forward_attempts`, `reachability_constraint_rows` and `reachability_replay_rows`. Reachability's successful retained forwards are also included in total `retained_forward_examples`; they must not be omitted or counted twice when comparing work. A fully completed reachability pass has 256 successful/attempted retained forwards, 81920 constraint rows and 327680 four-scale replay rows. Boundary arithmetic replay does not call `law_step` or phase observations; those calls occur and are counted in the unchanged later collocation stage.

`WORKER_CALLS.jsonl` and the per-call stdout/stderr/JSON receipts precede response parsing. Execution errors preserve unknown counters as unknown through `INCOMPLETE.json`. `TIMING.json` includes owner work and the final summary write; an external execution receipt must add process startup, compilation, transport and final archival costs. Do not infer training speed from tiny updates, early stopping, unmatched query budgets or a single wall-time observation.
