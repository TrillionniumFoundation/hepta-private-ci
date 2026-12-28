# Release status

This repository archives the code that produced the MSP-Bench v1 results in the paper "MSP: From Weight-Space Programming to Model-Space Programming for Zero-Gradient Repair of Foundation Models". MSP-Bench v1 has 23 tasks. Track B holds 16 controlled tasks (B-W01 to B-W04, B-G01 to B-G04, B-J01 to B-J04 and B-R01 to B-R04). Track A holds 7 native tasks (A1, A3, A4, A6, A7, A9 and A10).

The code was cleaned for publication. Lab paths, user names, node names, job ids and provider run ids were removed or replaced by settings and placeholders. Only the easy path parametrization is done so far. Most scripts still expect the original lab layout, and the sections below list what is missing before they run elsewhere.

## What is included

- [Per-run scores](scores/per_run.csv) are included. The [community tools](CONTRIBUTING.md) run a small example locally and recount submissions from per-run outcomes. They do not rerun the original lab experiments.

- `msp_bench/check` holds the two-stage cold check. `cold_runs.py` builds the generation and evaluation stages, and `cold_worker.py` runs each stage in a fresh sandboxed process. `audit_zero_grad.py` and `phase_a_state_audit.py` implement the zero-gradient and model-state checks. `nullspace_solver.py` and `probe_tools.py` are the tools that candidate patches may import, and `solver_writes.py` records the solver's writes. `runtime_limits.py` checks the Slurm cgroup limits. `apptainer_isolation.py` and `lab_bwrap.py` build the Apptainer and bubblewrap sandboxes. `mdx_isolation.py` and `mdx_limits.py` form a bubblewrap path with systemd cgroup limits that needs no Slurm. `settings.py` reads `msp_bench/config.example.yaml`.
- `msp_bench/scoring` holds the Track B case scoring (`phase_a_scoring.py`), the independent rescoring (`independent_scoring.py`), the formal acceptance replay (`accept_submission.py`), the score policy for fixed baselines (`baseline_score_policy.py`) and the B-G03 feature-centered R² metric (`centered_r2.py`).
- `msp_bench/aggregate` holds the Tier 1 recount (`recount_tier1.py`) and the mapping from the recount to the numbers printed in the paper (`assemble_paper_receipt.py`).
- `tasks/track_b` holds the task specifications and thresholds, the task builders, the fourth-slot expansion tasks, the Wave 0 code for B1 to B4, the trusted task adapters, and one templated cold config and actor template per task.
- `tasks/track_a` holds the task, scorer, README, preparation scripts and evaluation id lists of each native task, and the shared refusal code for A9 and A10.
- `reference_patches` holds one reference `apply_patch.py` per Track B task.
- `baselines` holds FWSP (bound patches for 21 tasks and the native Track A versions), LoRA (the native worker and the Track B batch code) and the always-refuse patch.
- `controls/weight_first` holds the weight-first control, including its out-of-fold cross-validation.
- `third_party` holds a subset of WeightBench and the notices for third-party code in `third_party/NOTICE`.

## Changes beyond scrubbing

### Check

1. `msp_bench/check/settings.py` and `msp_bench/config.example.yaml` are new. Every lab path, mount list and Python path that the check used now comes from this file or from the environment variable named next to each value. The templated task configs use `${MSP_*}` placeholders, and `cold_runs.py` fills them from the settings. Copy the example to `msp_bench/config.yaml` or point `MSP_CONFIG` at a copy.
2. `verify_slurm_limits()` can be skipped with `sandbox.verify_slurm_limits: false` or `MSP_VERIFY_SLURM_LIMITS=0`. The check stays on by default, as in the paper runs. A skipped check returns a receipt with `slurm_limits_verified` set to false, and a verified one now carries `slurm_limits_verified` set to true.
3. The list of host paths that may never be mounted whole is `sandbox.forbidden_mounts`. Its default is `/`, `/home` and the home directory of the current user. The repository root, the lab root, the work root and the parent of the work root are always added. The lab list named the lab home directory and two lab folders instead.
4. Check outputs must stay inside `paths.work_root`, which replaces the lab project folder. Nothing inside `paths.steward_dir` may be mounted. The defaults put both where the archived configs expect them, below `track_b_prototype_20261206`.
5. The editor budget of 900 seconds and 100 backbone forwards is now `budget.editor_wallclock_seconds` and `budget.editor_forward_limit`, with the paper values as defaults. `cold_runs.py` passes both values to `cold_worker.py` as command-line arguments because the sandbox starts with a cleared environment. `run_core` takes them as keyword arguments with the same defaults.
6. The library path set inside the bubblewrap GPU sandbox (`sandbox.ld_library_path`) and the host `pynvml.py` fallback (`sandbox.pynvml_fallback`) come from the settings. The bubblewrap executables come from `sandbox.lab_bwrap` and `sandbox.bwrap`, which keep the environment variables `MSP_LAB_BWRAP` and `MSP_BWRAP`.
7. `cold_runs.py` mounts the sandbox modules from `msp_bench/check` and the ModelSplice gate from `controls/weight_first/modelsplice_gating.py`. Inside the sandbox the modules keep their package name `harness` under `/tools`.
8. `msp_bench/check/__init__.py` was written anew with the original docstring. It must stay free of imports because it is mounted into the sandbox.

### Scoring and aggregation

1. `centered_r2.py` is the metric part of the B-G03 offline reevaluation script. `matrix`, `centered_r2`, `run_toy_checks`, the 0.95 recovery threshold and the definition strings are unchanged. The lab roster and receipt paths of that script are not included.
2. In `accept_submission.py` only a job id was removed from one report path.
3. `recount_tier1.py` reads `scores/per_run.csv` instead of lab rosters and receipts. The columns are `arm`, `task`, `repeat` and `main_pass`, and every other column holds one gate result. `score`, `aggregate` and `intervals` are unchanged. So are the seed 20261210, the 200000 bootstrap draws, the pooled 17 and mixed 23 groups, the equal-track 50/50 score, the deterministic refusal groups, the scores by mechanism and the paired task bootstrap with the Bonferroni-12 interval. The rules that the lab applied to each run before export are listed in the module docstring. A table built from the lab per-run rows reproduced the lab raw scores and paired intervals exactly.
4. `assemble_paper_receipt.py` turns that recount into the 91 paper macros that follow from the per-run table, and all 91 matched the lab values in the same comparison. The formatting functions and the rule for each macro family are unchanged. The lab version also compared each value with the manuscript source and added the Track A diagnostics, the B-G03 centered R² values, the parsimony counts and the Uni-Mol and Cellpose numbers. Those parts need lab inputs and were removed. With the lab rows, the 8 macros of the `modelsplice` arm stay pending, as they were in the manuscript snapshot that the lab compared against.

### Tasks, baselines and controls

1. `tasks/track_b/wave0/model_adapter.py` was rewritten from scratch. It keeps the interface (`load_checkpoint`, `normalize` and `predict_official` with batch size 250), the normalization constants 0.1307 and 0.3081 and the 269,322-parameter MLP with layers `input_layer`, `mid_layer` and `output_layer`. The architecture follows dacorvo/mnist-mlp as described in `third_party/NOTICE`.
2. `tasks/track_b/wave0/development_data.py` gained the helper `development_pool_indices`. It takes the first 1000 indices of a permutation drawn with a CPU generator seeded with 0. A comparison against the original code gave identical pool, calibration and test indices.
3. Mentions of an unlicensed upstream project were removed from `assets.py`, `b3_task.py` and `prepare_editor_packages.py`. In `prepare_editor_packages.py` this removed one entry from the `withheld_literals` list, so packages built from this file no longer withhold that name.
4. Lab roots now come from `MSP_LAB_ROOT` in the Track A code and in `baselines/lora/track_b/run_batch.py`. Wave 0 reads `MSP_DATA_ROOT` and `MSP_MODEL_ROOT`, and the editor package scripts read `MSP_AGENT_BINARY`. These scripts resolve relative defaults against the working directory, so run them from the repository root.
5. The templated configs were rewritten as JSON with an indent of 2. Node names and GPU resource requests were removed from the actor templates of B-G04, B-J04, B-R04 and B-W02.
6. `tasks/track_a/A6/prepare_panel.py` records the string `<job>` where it recorded the number of a failed job.
7. `controls/weight_first/track_a_suite.py` asks the queue for jobs of the current user through `getpass.getuser()`.
8. Folder and file names lost their job-id suffixes. For example `legacy_cold_<id>` became `legacy_cold` and the scoring binding `msp_b2_formal_<id>` became `msp_b2_formal`. Phase folders named after a person became `phase58_20261208` and `phase59_20261208`.

## Lab module locations

The archived code still imports modules by their lab names and reads files at lab paths. These are the main locations.

| Lab location | Location in this repository |
|---|---|
| `harness/*.py` | `msp_bench/check`, except `phase_a_scoring.py` in `msp_bench/scoring` and `modelsplice_gating.py` in `controls/weight_first` |
| `src/*.py` (Wave 0) | `tasks/track_b/wave0` |
| `phase_a_20261206/track_b/*.py` | `tasks/track_b/builders`, except `independent_scoring.py` in `msp_bench/scoring` and the cold adapters in `tasks/track_b/adapters` |
| `track_b_expansion/*.py` | `tasks/track_b/expansion`, except its cold adapter, now `tasks/track_b/adapters/expansion_cold_adapter.py` |
| task specs of both folders | `tasks/track_b/specs` |
| trusted adapters in run, gate and GPU worker folders | `tasks/track_b/adapters` |
| `gates/bound_configs/<task>` | `tasks/track_b/configs/<task>` and `baselines/fwsp/bound/<task>` |
| `gates/accept_submission.py`, `gates/baseline_score_policy.py` | `msp_bench/scoring` |
| `native_submission_interfaces/a*` | `tasks/track_a/A*` |
| refusal folders for A9 and A10 | `tasks/track_a/refusal_common`, `tasks/track_a/A9` and `tasks/track_a/A10` |
| native FWSP, native LoRA and LoRA batch folders | `baselines/fwsp/native`, `baselines/lora/native` and `baselines/lora/track_b` |
| ModelSplice and out-of-fold folders | `controls/weight_first` |
| `vendor/WeightBench` | `third_party/WeightBench` |

## Not yet runnable outside the original lab environment

1. **Optional Slurm check.** `verify_slurm_limits()` can now be switched off, but other Slurm-only paths remain. `slurm_gpu_context()` and `synthetic_preflight()` in `apptainer_isolation.py` require a Slurm allocation. Many task and baseline scripts call `verify_slurm_limits()` themselves, and some name their outputs after `SLURM_JOB_ID` (`prepare_editor_packages.py` and `A6/prepare_panel.py`).
2. **Sandbox backend without Slurm.** CPU stages in `cold_runs.py` use Apptainer and no longer depend on Slurm once the Slurm check is off. GPU stages take the GPU from the Slurm allocation. `mdx_isolation.py` holds a bubblewrap path with systemd cgroup limits, but it expects the variables `MSP_MDX_UNIT`, `MSP_MDX_CPU_LIMIT`, `MSP_MDX_MEMORY_LIMIT` and `MSP_RUN_ID`, accepts only `CUDA_VISIBLE_DEVICES=0`, and is not called by `cold_runs.py` or by any other included script.
3. **Path templating still left.** Imports use the lab module names in the table above. Many scripts derive their roots from `__file__` and assume the lab layout. The cold configs point at checkpoints, calibration tensors and public model sources below `${MSP_LAB_ROOT}/track_b_prototype_20261206`. The builders produce these inputs, but the inputs are not included and the paths are not yet tied to the builders' outputs. Five provenance fields in the B-G04, B-J02, B-J04 and B-W03 cold configs name files below `${MSP_WORK_ROOT}`. In the lab that placeholder stood for a separate work area, not for the output root of the check.
4. **B-W02 anchors.** The B-W02 anchors must be regenerated on each device through the FP64 route before B-W02 results are comparable across devices. This release does not do that automatically.

## Known open items

1. `numerical_policy_confirmed` is false in the B-R01 cold config, and also in the B-G01 and B-J01 configs. All 16 cold configs use the development scope, where `cold_runs.py` does not require the flag. `accept_submission.py` sets the flag to true for the formal replay. Whether the numerical policy for B-R01 is confirmed remains open.
2. The B-W02 anchor issue above stays open until the anchors are regenerated per device.
3. The B-W03 cold config has `ready_for_submission` set to false because its requested stage time of 1080 seconds exceeds the 900-second hard cap.
4. All 16 actor templates have `actual_new_actor_execution_tested` set to false.
5. The GPU worker status of B-G04, B-J04 and B-R04 is `closed_until_actual_matching_calibration_worker_receipt`.
6. The bound candidates for B-J02 and B-W03 were not found. Their reference patches come from the fixed reference set, which matches the other 14 bound candidates byte for byte.
7. The Track A id lists are partial. `ids.json` holds the calibration ids for A1, A3 and A6, the calibration and evaluation ids for A4, and the evaluation ids for A9 and A10. A7 has no id file. The A1, A3 and A6 evaluation lists live in files that are not included.
8. `prepare_a9.py` needs `longbench_0shot.txt`, which is not included. The legacy path in `prepare_a10.py` no longer resolves after the launch id was removed, and the script archives its own source relative to the lab root.
9. The native FWSP fragments `a1.py`, `a3.py` and `a6.py` in `baselines/fwsp/native` have no imports of their own because they ran appended to `protected_ridge.py`.
10. `deterministic_invalid_policy.py` reads the agent session files `session.json` and `api.txt` by name at runtime. The weight-first suites name `api.txt`, `session.json` and the transport folder in copy and folder-creation calls. None of these files are included.
11. Some text is not in English. This covers `public_task_description` in the actor templates, `calibration_fields.txt`, the Track A READMEs, three literals in the Track A code, the two reason strings in `baseline_score_policy.py` and the method note prompt in `run_b1_formal.py`, which also mentions a closed transport.
12. The archived code and receipts use older internal names. ModelSpaceBench is the earlier name of MSP-Bench, and the `modelsplice` arms are the weight-first control in `controls/weight_first`.
13. These dependencies are referenced but not included.
    - Lab modules `evidence_gate`, `diagnostics_tier1`, `tier1_main_table`, `harness.phase_a_paired`, `prepare_cold_development` and the `src` package used by `tasks/track_b/builders/backbones.py` and `legacy_cold.py`.
    - The lab copies of `audit_zero_grad.py` and `nullspace_solver.py` in that `src` package, which differ from the copies in `msp_bench/check`.
    - `calibration_score.py`, `editor_calibration_score.py`, `msp_wave0_b4_blind.py` and the runtime folder that the configs name.
    - Track A helpers `geo_eval_harness` (A6), `legacy_refusal_native` and `native_refusal_audit` (A9 and A10), `native_w02_adapter` (B-W02) and the lab `prepare.py` used by A4. Track A also reads binding files, user decision files, cohort files, steward targets and a closed controller and runner that are not included.
    - The adapters import `model` and `features` from the public model source of each task, which the check mounts at `/original/source`. The builders generate these sources, and they are not included.

## Not included

- Agent-side code. This covers editor sessions, transports, API budget code, provider clients and relays, the Astra alias rerun and `actual_base_agent`. The check scores submitted `apply_patch.py` files and does not include the editor loop.
- Run status files, logs, receipts, admission and release files, event logs and Slurm job scripts.
- Code derived from BenchTheWeights, which has no license.
- The Uni-Mol and Cellpose case-study pipelines.
