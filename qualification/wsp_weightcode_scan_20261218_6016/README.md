# WeightCode SCAN exact replay and fixed mechanism ablations

## Scope

This independently replays one released WeightCode SCAN program on its original real checkpoint. The historical session records Claude Opus 5.5 as the editor. It is not fresh GPT/LLM program discovery, the whole paper's replication, or evidence of HeptaTrader profitability. No fresh training comparator was run here. The base is the author's trained checkpoint.

The upstream source is https://github.com/Gen-Verse/WeightCode at commit `297c24db4b63c09a78d3552ac5f90865eaf95c9a`. Hugging Face artifacts are pinned to `Boom5426/WeightCode`, revision `4c27541829737b8a4c438634d12792043409706d`. The canonical rebuilt child SHA256 is `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`.

## Official run

The unchanged `uv run weightcode reproduce scan` exited 0. Dependency setup `uv sync --locked` also exited 0. Python 3.14.11, NumPy 2.5.4; 4 CPU threads, original 300-second update limit. The 803,975-parameter target is a width-128, four-block transformer. The program changes 257 scalars (about 0.032%). Its canonical child hash and both published test metrics match exactly: new composition accuracy 0/2,568 to 2,563/2,568 (99.8053%); old-task accuracy 996/1,000 to 996/1,000 (99.6%), with no old examples fixed or broken.

The program sets the jump input embedding to the mean of walk/look/run embeddings; sets the I_JUMP output row to the mean of I_WALK/I_LOOK/I_RUN output rows; and installs a calibrated I_JUMP bias. The bias uses the minimum model-predicted identity margin over generated nojump grammar commands. Label-conditioned old-example margins are printed as diagnostics. This is target-gradient-free but not forward-pass-free or data-free.

The driver's real-monotonic update time was 220.6127 seconds. Static source audit counts 10 forward calls and 15,195 sequences during editing (64 old examples, two batches of 964 commands, and 13,203 nojump grammar commands); base/child evaluation adds 7,136 sequences. The original editor's reasoning/search cost and base training cost are excluded. The command itself uses the official unisolated replay runner, after verification of the published program hash; no source modifications or timeout increase were used.

## Fixed-arm results

The nine-arm plan was written before reading local held-out outcomes. Every listed arm is reported. The three Gaussian controls use the same nonzero parameter support and match each tensor's update norm, subject to float32 rounding. They are three controls, not evidence of a universal random-edit success probability. All arms share the published corpus; this is not a newly sealed temporal test. No significance or cross-checkpoint generalization claim is made.

| Arm | Changed scalars | New exact match | Old exact match | New fixed / broken | Old fixed / broken | Evaluation seconds |
|---|---:|---:|---:|---:|---:|---:|
| `base` | 0 | 0.0000% | 99.6000% | 0 / 0 | 0 / 0 | 26.974 |
| `published_full` | 257 | 99.8053% | 99.6000% | 2563 / 0 | 0 / 0 | 27.885 |
| `embedding_only` | 128 | 0.0000% | 99.6000% | 0 / 0 | 0 / 0 | 26.294 |
| `head_weight_and_bias_only` | 129 | 26.5966% | 99.6000% | 683 / 0 | 0 / 0 | 30.876 |
| `embedding_and_head_weight_without_bias` | 256 | 0.0000% | 99.6000% | 0 / 0 | 0 / 0 | 36.941 |
| `negative_full_direction` | 257 | 0.0000% | 99.6000% | 0 / 0 | 0 / 0 | 25.213 |
| `same_support_norm_matched_random_seed0` | 257 | 0.0000% | 99.6000% | 0 / 0 | 0 / 0 | 26.956 |
| `same_support_norm_matched_random_seed1` | 257 | 0.3505% | 99.6000% | 9 / 0 | 0 / 0 | 24.646 |
| `same_support_norm_matched_random_seed2` | 257 | 24.6885% | 97.1000% | 634 / 0 | 0 / 25 | 38.728 |

The complete ablation evaluation consumed 72 measured forward calls / 32,112 sequences in 265.803 wall seconds. Both the original checkpoint bytes and in-memory canonical parameter hash remain unchanged. Candidates were evaluated independently from the source and never promoted to a live model.

## Interpretation

The full edit outperforms each tested component ablation. Embedding-only and the embedding-plus-head-weight edit without bias do not improve exact match. Head weight plus bias alone improves some commands, but is much weaker than the complete intervention. These controls support a coupled input/output-interface repair on this checkpoint. No transformer internal block is changed, so the result does not establish general interpretation of every hidden circuit.

For Hepta, this supports testing structured interface patches with explicit hypotheses and independent retention gates. It does not show that an output edit can recover absent state information, fix a reset-path implementation error, or guarantee an NDU global optimum. Separate checkpoint-specific feasibility and downstream reward evaluations are required.

The seed-2 random control improves 634 new examples but breaks 25 previously correct old examples. A target-only metric would reward that change; a zero-regression retention gate would reject it. Thus the random controls are not all zero, and their collateral damage is material.

## Remaining failures (post-evaluation diagnostic)

- `jump and jump`
- `jump and look`
- `jump and walk`
- `look and jump`
- `run and jump`

These cases were inspected only after the full fixed-arm evaluation and were not used for another edit. Full slot-level targets and predictions are in `ablation_run/diagnostics.json`.

## Evidence and replay

- `official_replay/receipt.json`: source/artifact pins, command exit, timing, precise scope and file hashes.
- `official_replay/official_result.json`: upstream command's raw result.
- `official_replay/centroid_meanrow_floor.py`: unmodified released program, with upstream license copied beside it.
- `official_replay/patch/`: original derived patch and delta arrays.
- `ablation_plan.json`: fixed arm list and control definitions.
- `run_ablation.py`: exact experiment driver.
- `ablation_run/result.json`: all metrics, tensor norms, candidate hashes, timing and base-immutability checks.
- `ablation_run/predictions.npz`: per-example predictions and correctness for every arm.
- `ablation_run/published_rebuilt.npz`: rebuilt published target, canonical hash recorded above.
- `summarize_ablation.py`: this report's generator; it makes no new forward calls.

To rerun, clone the pinned upstream commit, run `uv sync --locked`, then the official `uv run weightcode reproduce scan`. Supply the resulting run directory to `run_ablation.py --weightcode-root PATH --replay-run RUN_PATH --out NEW_OUTPUT_PATH`. An existing output directory is refused. The supplied plan requires the exact upstream commit and a successful exact upstream replay. Run the summarizer with the same upstream source and evidence directory only after the ablations complete.

## Repository publication

This directory publishes the driver, unchanged upstream SCAN program and license, frozen arm plan, complete arm metrics, and provenance. The file paths in the evidence list above refer to the complete retained archive `weightcode_scan_reproduction_20261218.tar.gz` (SHA256 `3352556658ea9d225aedc8ccdcdfa4243057ea8ca9ad61a08283d4697f448979`), which also contains per-example predictions, rebuilt checkpoint, original executed scripts, logs and receipts. The public driver only removes the future-annotations import to match repository Python guidance; its AST is otherwise identical to the executed driver. No rerun after that publication-only change is claimed.

Validation: original replay and all nine ablations exited zero; public driver parses and compiles. Repository `just fmt` was attempted in `codex-rs` but the local executor has no `just` executable. This change contains no Rust files.
