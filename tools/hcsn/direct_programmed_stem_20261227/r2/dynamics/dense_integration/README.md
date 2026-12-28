# Exact dense integration and protected-lane ablation

This stage authors a small FP32 readout on the CPU and evaluates it through all original dense weights of the existing 0.1B, 0.5B and 1B HCSN artifacts. It uses `DirectStemRuntime`, not a factorized substitute. It never writes to the parent artifact directories and performs no fitting, autodiff or GPU weight optimization.

The first nine output rows reconstruct the current v2 provider's explicit budget features. A tenth row reads DCT basis column 32 from the orthogonal hidden subspace and is named `orthogonal_history_probe`. That probe is diagnostic only. It is never treated as a value estimate, a budget constraint or an action score.

## Frozen input and output contract

The fixture contains 12 actual provider histories with 8 observations each, for 96 cases. It includes three initial priors, four budgets, cost-weight adoption at step 3 and rollback at step 6. All cases use the v2 nine-feature contract and infeasible-value sentinel `-2`. Observed histories are allowed to exceed a proposed budget; they do not execute external actions.

Input to the dense model is the nine provider features, padded by an explicit 32×9 encoder into the original 32D lane. The provider has already computed the posterior and policy values. This stage therefore qualifies dense execution and readout integration; it does **not** establish endogenous history reasoning in the dense model. The next projective-stem stage must take raw action/observation histories instead.

Output rows are:

1. posterior_ready
2. hold_endpoint_ready
3. emit_endpoint_ready
4. hold_value_div4
5. emit_value_div4
6. value_div4
7. observed_cost_div4
8. budget_margin_div256
9. stop_value_div4
10. orthogonal_history_probe

Actions are selected from rows `[8,3,4]` in zero-based indexing, with tie order `stop,hold,emit`. The readout is an approximate FP32 numerical profile; it does not reproduce the canonical Q24 wire bit-for-bit.

## Reproduce

Build the fixed CPU fixture from the v2 provider source recorded in its source contract:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/direct_programmed_stem_20261227/r2/dynamics/dense_integration/build_fixture.py --provider-repo /path/to/repository --output /new/fixture_directory
```

Run CPU readout construction followed by GPU forward evaluation, using new output directories:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 tools/hcsn/direct_programmed_stem_20261227/r2/dynamics/dense_integration/run_campaign.py --parent-root /home/alex/hcsn_direct_7ccdb09f/campaign_v1/models --output-root /new/campaign_directory --source-root /path/to/repository/tools/hcsn/direct_programmed_stem_20261227 --fixture /new/fixture_directory/fixture.json --gpu-python /path/to/rocm_environment/bin/python
```

The driver constructs all readouts on CPU before starting GPU subprocesses. GPU runs are sequential for comparable timing and bounded to 240 seconds per model. Each model performs a full-body pass, a lane-only ablation, altered body-state evaluation and streamed continuation. Each original dense tensor is hash-checked when loaded, and every original linear site executes.

To use a retained readout with an existing runtime, load `weights.npz`, apply `feature_encoder` to the nine decoded features, run the dense model with its recurrent `state`, then apply `readout_weight` and `readout_bias` to the returned `hidden`. Pass the returned dense recurrent state to the next call. Model and readout identities must match their manifests. This research adapter supplies no server authentication or action authority.

## Result

All three original dense models passed the fixed numerical checks. Full body and lane-only ablation each reproduced all 96 fixture actions. The exact feature-copy baseline has zero error, while dense reconstructions differ by up to 52, 72 and 76 Q24 units. Thus the readout must not be inserted as a bitwise-compatible replacement for the canonical v2 feature wire.

The orthogonal probe changes with body state. The nine semantic rows have zero body contribution in exact arithmetic because `E.T @ (I-E@E.T) = 0`. The observed semantic body effect is FP32 leakage, not newly acquired task knowledge. The retained conclusion is **no demonstrated semantic or scaling gain from the dense body** for this task.

See `DENSE_INTEGRATION_REPORT_ZH.md`, the three `QUALIFICATION.json` reports, complete readout weights, all 96 outputs and the original workload for details.
