# Release files (hosted on Hugging Face: `lzrbit/ALTER`)

The code in this repository is complete without these files, but reproducing the paper's numbers needs them: the
training sets and layouts cannot be regenerated from public data alone, and the trained adapters and per-episode records
let the costly steps be checked without re-running them. They are hosted as the Hugging Face dataset
[`lzrbit/ALTER`](https://huggingface.co/datasets/lzrbit/ALTER). Download them to `$WSP_ARTIFACTS` (default
`$WSP_DATA_ROOT/artifacts`); every default path in the scripts follows the layout below.

```bash
source env.sh
hf download lzrbit/ALTER --repo-type dataset --local-dir "$WSP_ARTIFACTS"
python scripts/setup/fix_after_download.py
```

Sizes are measured on the hosted files. "Tables" names the paper tables that need the file (II main results, III
per-tier results, IV generalization and task sequence, V ablations, VI session cost).

## Public inputs (not re-hosted)

| What | Source | Size | Local path |
|---|---|---|---|
| Base policy pi0.5 fine-tuned on LIBERO | Hugging Face `lerobot/pi05_libero_finetuned_v044` | 7.47 GB (`model.safetensors`) | `$WSP_BASE_POLICY` |
| The base policy's training data (LIBERO in LeRobot format), used for the guard probe set, the Fisher diagonal and the replay pool | the dataset named on the base policy's model card | tens of GB | `$WSP_DATA_ROOT/datasets/libero_lerobot` |
| LIBERO simulator and tasks | PyPI `hf-libero` 0.1.4 (installed by `scripts/setup/install_env.sh`) | | Python environment |
| LIBERO-PRO perturbation files (`bddl_files/`, `init_files/`) | the LIBERO-PRO release | < 1 GB | `$WSP_THIRD_PARTY/LIBERO-PRO-data` |

## Hosted files

| # | Path under `$WSP_ARTIFACTS` | Content | Size | Files | Tables |
|---|---|---|---|---|---|
| 1 | `datasets/ss0_guided3`, `datasets/gs1_guided3` | training sets of the two new tasks (LeRobot v3: 42 demos / 3,087 frames and 23 demos / 3,019 frames; two 256 x 256 cameras) | 0.40 + 0.39 GB | 18 | II-V (training) |
| 2 | `datasets/ss0_guided3_rep` | ss0 training set plus 792 replay frames (20%; 46 demos / 3,879 frames) | 0.50 GB | 10 | II (replay rows) |
| 3 | `adapters/ss0/lora_s1000`, `adapters/ss0/lora_s2000`, `adapters/gs1/lora_s1000` | the gradient LoRAs (PEFT dirs; `adapter_model.safetensors` 56.3 MB each) | 0.17 GB | 27 | II-V |
| 4 | `adapters/ss0/baselines/{ewc,olora,inflora,kl,replay,kl_replay_0.8B}_s{1000,2000}` | training-time baselines at the selected hyperparameter | 0.68 GB | 118 | II, III |
| 5 | `adapters/ss0/edits/{agent/session_*,alter_r_s0.3_s1000,alter_r_s0.3_s2000,alter_n_s1000,alter_n_s2000}` | the four agent submissions, and ALTER-R(0.3) and ALTER-N of both seeds; **the other edited adapters are not hosted** (regenerate with step 4 after step 2) | 0.45 GB | 72 | II, III |
| 6 | not hosted | gs1 edits (`alter_r_s{1,0.3,3,10}`, `alter_n`, `nullspace_e0.9`): step 4 with the gs1 moments | | | IV(a) |
| 7 | `adapters/sequence/step2/G_on_{lora,alter_r,alter_n}_s*` | the six step-2 LoRAs G; edited G and the final rank-64 adapters are not hosted ("Task sequence" in README) | 0.34 GB | 60 | IV(b) |
| 8 | `probes/{guard,newtask}_probe_set.{npz,json}`, `probes/gs1/...` | probe sets: demonstration frames with action chunks and fixed noise / flow-time draws (guard / new task samples: ss0 6,464 / 264, gs1 4,016 / 288) | 4.43 GB | 10 | moments for II-V |
| 9 | not hosted | input second moments per module (131 files per role, float64; 3.80 GB per role, 22.8 GB for both tasks): step 2 from the hosted probe sets, about 6 min per task on one GPU | | | II-V |
| 10 | not hosted | moments on "base + step-1 adapter" (5 roles x 6 step-1 models, 19 GB per model): deleted after use, re-recorded by `scripts/sequence/record_seq_acts.py` | | | IV(b) |
| 11 | not hosted | EWC Fisher diagonal and guard bases for O-LoRA / InfLoRA (2.3 GB): step 3a | | | II (training-time rows) |
| 12 | `layouts/farm/...`, `layouts/MANIFEST.json` | LIBERO-PRO layout suites: training, practice (seeds 1150-1349), held-out (1500-1649) and spare (1650-1799) layouts with their usable-seed lists, for both tasks | 11 MB | 630 | all evaluation |
| 13 | `plans/*.json` | episode plans: `ss0_practice`, `ss0_heldout`, `ss0_spare`, `t2gs1_heldout` (gs1 H), `t2gs1_spare` (gs1 H2), `t2gs1_practice` | 0.8 MB | 6 | all evaluation |
| 14 | `records/{table2_3,table4a,table4b,table5,frontier}/<arm>.<plan>.jsonl` (+ `<arm>.<plan>.strict.json`) | per-episode held-out records of every arm in the paper (600 episodes per arm and plan), incl. the base policy on every plan, with their strict-recheck reports | 0.33 GB | 224 | II-V (step 7 without a GPU) |
| 15 | `records/practice/...` | practice-pool records of the base policy and S (the agent's baseline), the harness's pool and baseline files, and the practice records behind the baselines' hyperparameter selection and the gs1 strength | 22 MB | 22 | harness |
| 16 | `sessions/<session>/...` | the four agent sessions: `log.jsonl` (agent messages and tool calls with arguments and results), `ledger.jsonl`, `state.json`, `config.json`, `notes.md`, `edits_registry.jsonl`, `summary.json`, `submission/{program.py,rationale.md,submission.json}` | 0.4 MB | 40 | II (agent rows), VI |
| 17 | not hosted | the read-only inputs of the agent's sandbox (base weights of the 130 modules, S, the three roles' moments, practice pool): mostly the files of items 3, 9 and 15 again | | | to run new sessions |
| | `arm_map.json` | paper table row -> arm name in the records -> record and adapter files, with success rates recomputed from the records | 0.1 MB | 1 | II-V |

Total: 7.7 GB in 1,239 files (including the dataset card `README.md`).

Files that the code recomputes in minutes (second moments, most edited adapters, the Fisher diagonal and bases) are
not hosted, to keep the download small. Second moments are recorded on a GPU and are not bit-reproducible across
hardware, so regenerated moments, and adapters edited with them, can differ from the paper's in the last bits; the
hosted adapters of the agent submissions, ALTER-R(0.3) and ALTER-N allow exact checks of Table II's main rows.

## After downloading

Run `python scripts/setup/fix_after_download.py` once (after `source env.sh`; `--check` reports without changing
anything). The metadata files refer to other files through the placeholders `${WSP_ARTIFACTS}`, `${WSP_BASE_POLICY}`,
`${WSP_DATA_ROOT}` and `${LIBERO_CONFIG_PATH}`; the script replaces them with the local values in every `.json`,
`.jsonl`, `.md`, `.txt` and `.yaml` file and gives the layout dirs the mode `wsp_layouts.verify_manifest` expects.
This is required:

- The evaluator compares `adapter_config.json` `base_model_name_or_path` with the base policy it loads.
- `wsp_layouts.verify_manifest` compares the manifest's `dir` entries with the dirs LIBERO-PRO resolves.

Notes on the hosted files:

- Weights, probe sets, training data, layout states and per-episode records are byte-identical to the
  files the paper used; `adapter_sha256` in the records matches the hosted `adapter_model.safetensors`.
- Metadata was cleaned for release: absolute paths became placeholders or `<unreleased>/...` (files that are not
  hosted; provenance only), internal batch names were replaced and non-English notes removed. Numbers and hashes were
  not changed, except the sha256 of one layout record in `layouts/MANIFEST.json`, updated for that record's cleaned
  copy. The adapter manifests are `wsp_adapter.json` and `wsp_edit.json`, the names this repository reads.
- Records keep the arm names used during the experiments; `arm_map.json` maps each paper row to them, and
  `paper_tables.py --rename OLD=NEW` relabels them. The frontier reference arms keep the names `wsp_eval/frontier.py`
  uses.
- Labels that enter seeds or fingerprints are kept: the `round3/...` prefix of the new-task probe sets' `source` field
  (it seeds each sample's noise and flow time), the `round3_fingerprint` key of the layout manifest, and the file name
  `pilot_summary.json`. That file's paths were cleaned, so the dataset fingerprint recorded in the adapter manifests
  (computed on the original) differs from one recomputed on the hosted copy; it is provenance only and is not checked.
- Cached base-policy losses (`probes/**/cache/`) are not hosted: they are keyed by code hashes and absolute paths and
  are recomputed on first use.
- No file contains credentials.
