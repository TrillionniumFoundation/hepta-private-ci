# Fixed forward-feedback direction probe, v4

This is an adaptive continuation after the [saved v3 result](../reachable_inverse_20261221/RESULT_REPORT.md): every registered target trajectory became reachable, but all four fitted autonomous candidates worsened fit CE and correct count. V4 freezes one inherited direction and evaluates four negative points. It does not rerun v3, refit a direction, alter lambda, or change the model equations.

The frozen v4 experiment has completed once. All four negative probes improved fit CE and kept 195/256 correct; factor -1 was selected. Its development CE worsened and correct count fell from 1135 to 1133. See [RESULT_REPORT.md](RESULT_REPORT.md), [independent saved audit](SAVED_RESULTS_AUDIT.md), and [complete raw archive](RAW_RESULTS.zip). The archive retains the original pre-execution source handoff and its precise identities.

## Fixed experiment

Let `c0` be the original raw model's 32 effective upper-cell coefficients, and `c3` the coefficients saved for v3 round0 candidate3, whose trajectory scale was 0.125. Define `D=c3-c0`. The only new models are:

`c(tau)=c0+tau*D`, for `tau = -1, -0.5, -0.25, -0.125`.

These are effective coordinates, including the positive Call/Risk gains. The sealed worker converts the gains back through inverse softplus. This is different from interpolating raw gain parameters. Each probe starts at the same original raw checkpoint. Nonfinite coefficients or a gain below `1e-8` are rejected and logged without clipping or trying another factor.

All four valid points receive fresh, original free forwards on the same fixed 256-example fit panel. Acceptance requires raw-fit CE minus more than `1e-10`, with correct count at least 195. The smallest CE among acceptable points is selected; if none passes, the original raw model remains final. The final model receives exactly one full1495 development evaluation. Development is not used to select the direction or factor.

The existing raw fit and positive-one observation are verified and reused from the parent archive. They are not new forward queries. A positive-one loss increase does not prove that a negative factor will help. These four finite probes also do not establish the sign of the local parameter directional derivative. See `METHOD.md` for the distinctions.

## Files and dependencies

| File | Role |
|---|---|
| `PROTOCOL.json` | Four fixed factors, source and archive identities, reuse checks, selection and parent costs |
| `feedback_parent.py` | Read and verify parent ZIP, saved features/labels/metrics, parameter identities and direction |
| `run_feedback_edit.py` | Pure-forward candidate owner, selection, final frozen-parameter checks and receipts |
| `METHOD.md` | Mathematical interpretation and limits of reverse-direction probing |
| `HISTORY.md` | Explicitly adaptive origin of the continuation |

The owner imports the exact hash-pinned `Worker` receipt class from `../reachable_inverse_20261221/run_reachable_inverse.py`. It uses only the sealed v2 `patch`, `features`, `inspect` and `evaluate` operations. The v3 receipt module imports its own `reachable_targets.py` and v2 `force_solver.py`; these source identities are pinned even though v4 never invokes their target or regression functions. There is no new native implementation to compile.

## Input identities

| Input | Required SHA256 |
|---|---|
| Parent v3 complete `RAW_RESULTS.zip` or identically hashed `RESULTS.zip` | `f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73` |
| Original raw checkpoint | `143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299` |
| Original5999 fit input | `02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b` |
| Frozen1495 development input | `ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6` |

The protocol separately pins 12 parent members. Parent verification checks the saved raw parameter bits against the checkpoint, the exact fit panel and labels, saved-logit CE and accuracy, readout consistency, candidate3 coefficients and its frozen134 coordinates, and the parent's zero accepted edits. The parent ZIP is read by specific verified members; arbitrary ZIP paths are not executed. Parent snapshots and checks are saved in the new output directory.

The original fit split can be reconstructed with [RESTORE_TRAINING_INPUTS.md](../qvi_sensitivity_20261221/RESTORE_TRAINING_INPUTS.md). No official test input is required or permitted by the protocol.

## Reproduction after review

From the repository root, compile the unchanged worker or reuse its appropriately bound binary. The recorded run reused the hash-bound parent binary instead of recompiling it; the commands below describe a fresh reproduction.

```bash
rustc --edition 2024 -O tools/hcsn/inverse_force_20261221/inverse_force.rs -o /tmp/hcsn_v2_inverse_worker
python tools/hcsn/feedback_edit_20261221/run_feedback_edit.py \
  --worker /tmp/hcsn_v2_inverse_worker \
  --fixtures codex-rs/hepta-neuron/fixtures/hcsn_qvi \
  --fit-inputs /absolute/path/to/fit_inputs.bin \
  --parent-results /absolute/path/to/RAW_RESULTS.zip \
  --protocol tools/hcsn/feedback_edit_20261221/PROTOCOL.json \
  --output /absolute/path/to/new_empty_v4_output
```

The input bundle needs this directory, the seven sealed source files listed in the protocol, the two fixtures, the restored fit input and the complete parent result ZIP. The output directory must be empty. Failed attempts are retained in separate directories rather than overwritten.

## Output and cost accounting

Each probe saves its coefficients, candidate checkpoint, real fit features/metrics and `PROBE.json`, or its explicit gain/nonfinite rejection. `DIRECTION.json` identifies the inherited direction and existing positive-one observation. `RAW_FIT_REFERENCE.json` states that no new raw fit forward occurred. Every sealed patch checks all134 frozen raw coordinates; final inspection independently checks them again.

With four feasible probes, the new work contains exactly1024 fit forward examples and1495 final development examples:2519 omitted-trace forwards, no retained forward, no forced law/phase call, and no body BP/JVP/VJP or regression. The owner's counter gate checks the exact total, accounting for any probes rejected before evaluation. All patch/startup/validation/artifact work still contributes to elapsed time.

The unchanged receipt class writes stdout, stderr and call metadata before parsing. Unexpected failures retain `INCOMPLETE.json`, partial known counters and explicit unknown calls; unknown work is not assigned zero cost. Final `TIMING.json` includes the main summary write, while the executor adds startup, compilation, transfer and archive costs.

The verified parent execution costs and protocol references to v2/v3 plus both v3 build failures remain in the result. Avoid summing overlapping inner and outer timers; the truncated second-build total remains unknown. Reusing a trained direction and raw-fit measurements reduces new queries but does not make their historical cost disappear.

The new four-point selection uses forward feedback only. Its inherited direction used analytic output CE information, so the complete method is not globally derivative-free. The accepted point demonstrates improvement along one existing direction on this fit panel. Its observed development deterioration leaves generalization unresolved, and establishes no end-to-end training speedup or large multimodal model superiority. The separate [saved-v3 algebraic analysis](analysis/README.md) records its own additional offline OLS/QP work; those diagnostics were not part of v4 selection.
