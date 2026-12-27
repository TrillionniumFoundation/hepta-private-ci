# HCSN worker cost role differentiation

This independent phase fits worker-cost and conditional nonzero-exit readouts on full HCSN hidden features. It imports a frozen previously edited body, creates a **fixed random 16→D frontend**, and edits only new FP32 readout weights and biases. It neither retrains the body in this domain nor grants action authority.

## Inputs, targets and evidence

The frozen dataset is `hepta_worker_cost_v1.npz`, SHA256 `cefbf1043cd34b9a2b269b6039197a98eacfd98f6b381f5e55cbb56f91148405`. It supplies 39,974 training and 6,682 development physical executions. The worker retrospective test is not materialized or evaluated by this phase.

Inputs are eight executable-class one-hots, four request resource quantities and four archived-valid-value presence bits. Presence does not imply an explicit user setting. No request text, arguments, environment, stdin, logs, source/request identity or outcome enters model input. Each request is one independent cold event. There is no claimed queue/load history.

Targets are `log1p(supervisor_elapsed_ms/1000)` and conditional nonzero process exit on qualified, uncensored, authoritative durable receipts. Duration includes supervisor setup/output draining; nonzero exit does not mean user-task failure. The decoder returns a back-transformed log location, not arithmetic expected elapsed time. Missing action, confidence and uncertainty remain absent; runtime returns advisory `abstain`.

For causal availability, 11-role requirements and the legacy-port boundary, see the root `WORKER_COST_ROLE_CONTRACT_ZH.md` and its JSON contract. Original quote input8/heads4/4/1 artifacts stay separate. Worker artifacts use `hepta.hcsn.stem.worker-cost-role.v1` and cannot resume the original campaign trainer.

## Frozen computation

`SOURCE_MANIFEST.json` records the four sources frozen before preparation: `common.py`, `data.py`, `fit.py` and `phase.py`. The original six campaign files are dependencies verified against each parent checkpoint, and are not edited.

Each rolling fold has training-fitted resource normalization. UTC cut days are December 4/7/10/13/16, 2026; whole request groups crossing boundaries are excluded. Fit/validation counts are 10,718/8,277, 19,002/13,945 and 32,947/7,023. `prepare` stages whitelisted train/development rows; fitting and selection use training folds only. Development metrics are computed after configuration and patch are saved. No CLI command performs a worker test evaluation.

Exact duplicate inputs are compressed while preserving every physical execution's count and targets. Separate fold normalizations yield 6,612 unique encoded inputs across prepared views. The cache requires identical model, numerical profile and cold state. Full hidden coordinates are retained, with explicit host-float64 `math.tanh`, nearest-even Q24 and FP32 readout input.

Cost fitting uses weighted economy SVD ridge; exit fitting uses binomial Newton IRLS with diagonal-PCG. Both standardize only fit rows. The alpha grid is `1e-6, 1e-4, 1e-2, 1, 100, 10000`. Independent head selection minimizes internal request-group macro MSE/Brier. No global autograd pass crosses the body.

## Commands

Use NumPy and a compatible pinned PyTorch runtime. Set `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS` before launch. Actual runs use 2 threads and Pocket4 ROCm. Resolve placeholders to explicit paths and the actual checkpoint SHA.

```bash
python phase.py prepare --dataset /path/hepta_worker_cost_v1.npz --output /path/worker_run
python phase.py fit --output /path/worker_run --arm metadata --cpu-threads 2
python report_baselines.py --output /path/worker_run

python phase.py collect --output /path/worker_run --arm 0p1b_transfer \
  --parent /path/0p1b/best.pt --parent-sha256 PARENT_SHA256 \
  --model-source /path/frozen_campaign_sources --scale 0.1B \
  --device cuda --cpu-threads 2 --time-budget 180

python phase.py fit --output /path/worker_run --arm 0p1b_transfer --cpu-threads 2
python phase.py materialize --output /path/worker_run --arm 0p1b_transfer \
  --device cuda --cpu-threads 2
```

After `collection_pause`, repeat the identical collection command. It validates complete chunks before continuing. A completed cache returns after checking its receipt. Fitting and materialization refuse to overwrite a selected or published artifact. A changed source, normalization, target or design requires a new named phase.

The matched original-body control uses a separate arm such as `0p1b_initial`, the same 100M parent and `--initial-body`. It reconstructs the original seed and verifies all body tensors against initial hashes. For 500M/1B use independent arms, their own parent SHA and `--scale 0.5B` or `--scale 1B`. The frontend is always freshly initialized with seed 4987801 and remains fixed.

Expected full counts are 100,782,083 / 503,603,203 / 996,587,523. Full materialization asserts scale. Actual learned elements are separately compared against imported body, fixed random frontend and zero FP32 heads. A body parameter count is not an update count.

The two exit logits symmetrically encode one fitted log-odds value as `[-f/2,+f/2]`. There are 3(D+1) physically stored head parameters and 2(D+1) independently fitted coefficients. Net changes count actual stored tensor elements, not independent degrees of freedom.

## Runtime qualification

`materialize` verifies the selected feature receipt, plan and patch; saves a portable CPU-tensor checkpoint; and reloads it for the complete development partition. Cached/reloaded hidden must be identical. Predeclared CPU/GPU output and metric tolerances reject failures as `qualified=false`. This qualifies execution correctness, not accuracy advantage or probability calibration.

`WorkerCostRuntime.shared_step` verifies pinned bridge sources and wraps one cold `SharedLatentSession` call. It binds schema, raw units, normalization, generation, weights, numerical profile, source frontier, NDU snapshot and cell identifiers. Full hidden uses the shared encoder port. The typed worker estimate is separate from actual measured inference latency. No owner signature, queue age, peak memory, task utility or action proposal is synthesized.

The low-level loader can run another device/profile for research; it freezes and reports that instance's profile but does not make it qualified merely by loading. Published qualification applies only to the recorded collector/runtime profile. `qualify_worker_shared_runtime.py` rejects a different profile. A production owner must enforce an accepted profile and native admission contract; that integration is not claimed here.

The CPU numerical/ABI fixture requires an actual tiny campaign checkpoint with width ≤64:

```bash
python qualify_numeric_runtime.py --parent /path/tiny_campaign/last.pt \
  --model-source /path/frozen_campaign_sources \
  --bridge-source /path/shared_latent_runtime_sources --output /path/cpu_fixture
```

It verifies source/initial-body reconstruction, direct/shared full-width equality, one shared forward, invalid resources and weight-mutation rejection. Separate solver qualification compares duplicate aggregation with expanded arithmetic. Synthetic fixture targets and tiny models are not evidence of target-scale learning. Actual reports and hashes are in `results/`; large real checkpoints stay at their recorded authorized worker paths.
