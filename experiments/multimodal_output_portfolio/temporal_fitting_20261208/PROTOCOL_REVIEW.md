# Temporal proper-kernel fitting study v1

This is a new exploratory study designed after the earlier DEV results. It tests temporal credit and conditional joint-law fitting on the existing public integer-observable task. It does not train the delivery NDU objective or test natural-language semantics. The original 49 source files and original manifest must remain byte-exact; eleven new Python modules/tests extend that snapshot under a new manifest.

## Frozen scientific population

Four pinned original ancestors each receive two new training replicates, 2026120801 and 2026120802, and three conditions:

| Condition | Shared steps per path | Adam updates | Conditional tasks per run | Latent paths per run | Core transitions per run |
|---|---:|---:|---:|---:|---:|
| H1-U24 | 1 | 24 | 360 | 1,440 | 1,440 |
| H3-U24 | 3 | 24 | 360 | 1,440 | 4,320 |
| H1-U72 | 1 | 72 | 1,080 | 4,320 | 4,320 |

Each update averages all 15 public-input masks of one underlying source, at fixed parameters, before one optimizer step. All runs use the same 24 TRAIN sources. Each replicate fixes its source order in advance; H1-U72 cycles through that order three times, using new owned core/emission noise in later passes. The two H1 conditions have exactly identical first 24 cases, noise and initialization. Their model, buffers, execution, Adam and history must agree at update 24; run metadata and serialized file hashes need not match.

H3 shares tasks and noise seeds with the H1 prefix, but later transitions consume additional noise and trained parameter trajectories can diverge. Each existing shared step has dt=0.5, so total forward time is 0.5 for H1 and 1.5 for H3. H3-U24 and H1-U72 match core-transition counts only; optimizer, decoder and total compute costs differ.

The complete formal training population is **24 runs, 960 optimizer updates, 14,400 conditional tasks, 57,600 latent paths and 80,640 core transitions**.

## Objective and optimizer

The unchanged `kernel_cv_k4` objective maximizes the canonical joint kernel score with four particles, exact text Rao–Blackwellization and complete pathwise/global-hit/raw-emission derivative terms. The kernel bandwidths remain 0.1/0.3/1 and emission sigma remains 0.035. The canonical objective is reported separately from the gradient surrogate's numerical value.

Generator-only Adam uses learning rate 0.001, betas (0.9,0.999), epsilon 1e-8, zero weight decay and global generator clip 5. Actor and both critics remain frozen. Actual None gradients remain None and are skipped by Adam; true zero tensor gradients remain tensors. Complete preclip core gradients, parameter changes and None/zero distinctions are retained. A clip factor is not interpreted as the proportional size of an Adam parameter update.

## Fresh TEST

All 24 final checkpoints and four original initial checkpoints are evaluated under both H1 and H3 forward schedules, using a new TEST namespace with 16 sources, all 15 masks and four particles per task. Every particle produces actual text, PNG, PCM audio and lossless APNG files with exact canonical readback. The population is **13,440 conditional tasks, 53,760 latent paths, 107,520 core transitions, 53,760 four-modal bundles and 215,040 media files**.

No TEST dispatch is admitted until all 24 training endpoints and checkpoint chains have completed and the full 28-model registry is pinned. There is no checkpoint selection or TEST tuning. The primary metric is the proper joint kernel U statistic at K=4, larger being better. Three primary contrasts compare H3-U24−H1-U24, H3-U24−H1-U72 and H1-U72−H1-U24 within each ancestor, replicate and evaluation horizon. Secondary contrasts compare each trained endpoint with its initial ancestor at the same horizon. All 48 primary and 48 secondary contrasts are retained.

Twenty-one metrics include proper text Brier, defined known-law calibration, reconstruction, actual text accuracy, outside-task mass and finite-K log-emission diagnostics. Negative U estimates remain negative; structural undefinedness retains its predefined denominator. The analysis averages masks within source and then all 16 sources, with one shared set of 2,000 source-cluster bootstrap resamples using seed 2026120803. The two training replicates are separate. Intervals are nominal conditional summaries, with no multiplicity or retraining-distribution coverage.

## Qualification, chunks and cost

Qualification is five logical tasks: one component-test task and four ancestor tasks. There are 52 component tests (37 inherited, six new worker/plan, six analysis, three checkpoint-reader). Component media count is 88. The new worker component includes three complete fixture updates to verify nonempty-Adam cold continuation: 45 tasks, 180 paths, 180 transitions and zero actual codec media. Other component work is separately counted by retained receipts and observed Python API call/return events; overlapping API layers are not summed, and a return event is not automatically a successful call.

Each ancestor task performs H1/H3 complete 15-mask K4 updates, checkpoint 0/1 strict restores, and complete actual evaluation under both horizons. Across four ancestors this adds 120 training tasks/480 paths/960 transitions plus 120 evaluation tasks/480 paths/960 transitions/1,920 media files. All five tasks must have the exact new source/runtime. Old qualification does not authorize the study.

Training supports contiguous whole-update chunks of at most 24 updates. Registered checkpoints are 0/24 or 0/24/48/72; every additional operational chunk end is retained. Exact predecessor and checkpoint bytes, full scientific state and source/protocol/runtime/condition/replicate bindings gate continuation. Failed or partial prefixes are not accepted. A 24-update default partition has 40 tasks. TEST has 224 logical cohorts, each containing one model, one horizon, four sources, 60 tasks, 240 bundles and 960 media files.

Earlier actual Colab assay timings suggest approximately 144 seconds of objective work for H1/U24 and 204 seconds for H3/U24, or about 6,230 CPU seconds for all training. These are planning extrapolations, not measurements of the new worker. Import, optimizer, checkpoint and retention overhead must be measured in the new qualification. The runtime must respect its 600-second cap, 240 MiB retained archive limit and at most 32 transport artifacts without removing samples.

Failure retains the complete plan, attempted prefix and failed state and stops the run. There is no dropping, resampling, automatic scientific retry or successful-subset analysis. Unknown transport status is reconciled against the original canonical job before further dispatch.

The machine protocol is generated from the plan. Its canonical payload pin is `9774fdd75a5a1df8a15e49408fe72119c4b66e3283ee54c0cf4fcf0b7fa7e7a5`; its formatted JSON byte pin is `c5865bd77809fe5dd60a0d87c13236e8b0b7aa534b04de5db5568be9de2f365b`. These are distinct bindings. At the prequalification review stage, no new formal training or TEST has run.
