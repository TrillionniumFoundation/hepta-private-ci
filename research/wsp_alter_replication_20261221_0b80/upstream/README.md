# ALTER: Agent-Led Tuning-free Editing for Robots

Official code for *Learn, Then Edit: LLM-Agent Weight-Space Programming for Continual VLA Learning*.
Release files (datasets, adapters, statistics, per-episode records, session logs):
[huggingface.co/datasets/lzrbit/ALTER](https://huggingface.co/datasets/lzrbit/ALTER).

A vision-language-action policy (pi0.5) first learns a new task with ordinary gradient LoRA fine-tuning, which
causes severe forgetting of old tasks. An LLM agent then **edits the LoRA update without gradients**: it reads the
LoRA factors and the per-layer second moments of new-task inputs (C_n) and guarded old-task inputs (C_g), and writes
a short closed-form program. All four sessions of the paper converged on an input-side ridge map of the factor A:

    A' = A C_n (C_n + s C_g + mu I)^-1,      B unchanged

the exact minimizer of `E_new||(dW' - dW_S)x||^2 + s E_guard||dW' x||^2 + mu||dW'||_F^2` over *all* dense updates,
so the edited adapter keeps its rank and deploys exactly like the original. One generalized eigendecomposition gives
the whole monotone trade-off path in the strength s.

## Repository layout

| Path | Content | Needs |
|---|---|---|
| `wsp_cl/` | the editing library: LoRA I/O, ridge map, the recipe ALTER-R (F_s), guard null-space projection, AlphaEdit (ALTER-N), RegMean, SVD truncation, RETAIN scaling, strength path, adapter concatenation | numpy, scipy, safetensors |
| `programs/` | the four weight programs submitted by the agent sessions, verbatim | numpy, scipy |
| `examples/minimal_ridge.py` | self-contained check of the closed form on random matrices | numpy |
| `wsp_eval/` | paired evaluation on fixed episode plans, strict success recheck, probe sets, input second moments, cluster-bootstrap statistics, frontier gain | pi0.5 stack (statistics: numpy, scipy) |
| `wsp_policy/` | pi0.5 policy wrapper, LIBERO / LIBERO-PRO environment, LoRA training hooks and the training-time baselines (EWC, O-LoRA-style, InfLoRA-style, KL anchor, stacked LoRA for sequences) | pi0.5 stack |
| `scripts/` | one command per reproduction step (below) | see each step |
| `harness/` | the agent harness: gateway, seven MCP tools, sandboxed kernel, the brief given to the agent | Linux host with root; see `harness/README.md` |
| `tests/` | toy tests on synthetic data | numpy, scipy, safetensors, pytest |
| `ARTIFACTS.md` | the large files this repository expects under `$WSP_ARTIFACTS` | |

## Installation

Editing library, programs, statistics, tests (any OS, no GPU):

```bash
pip install -e ".[dev]"        # numpy, scipy, safetensors, pytest; Python >= 3.10
```

Full pipeline (Linux, one NVIDIA GPU with 40 GB, CUDA 12.8 wheels, Python 3.12):

```bash
cp env.example.sh env.sh && $EDITOR env.sh && source env.sh
bash scripts/setup/install_env.sh           # venv from requirements/pi05.lock.txt
```

Pinned versions: LeRobot 0.6.1, PEFT 0.21.2, torch 2.11.0 (cu128), transformers 5.5.4, hf-libero 0.1.4,
robosuite 1.4.0, mujoco 3.8.1. Three things are not installed by the script:

- the base policy: Hugging Face model `lerobot/pi05_libero_finetuned_v044` (called `v044` in the code), copied to
  `$WSP_BASE_POLICY`;
- LIBERO-PRO's perturbation files (`bddl_files/`, `init_files/`) under `$WSP_THIRD_PARTY/LIBERO-PRO-data`;
- the release files of the paper under `$WSP_ARTIFACTS` (`ARTIFACTS.md`).

## Quick start (no weights, no GPU)

```bash
python examples/minimal_ridge.py     # closed form == dense minimizer; monotone path; RegMean / AlphaEdit as family members
pytest -q                            # 10 toy tests, a few seconds
```

Editing a LoRA adapter needs the adapter dir `S/` (PEFT LoRA with scale 1, i.e. `lora_alpha = r`) and a statistics
dir with one sub-dir per role, each holding `<module_key>.npz` with arrays `n`, `mean`, `second` (= E[x x^T] of
that module's inputs):

```
STATS/newtask/           new-task demonstration frames that the LoRA was not trained on
STATS/guard_practice/    all guarded old-task demonstration frames
STATS/guard_practice_a/  the old task that shares the new task's instruction (tier a)
```

```bash
python -m wsp_cl.edit recipe    --s-dir S --stats STATS --s 0.3 --out S_wspr03      # ALTER-R(0.3)
python -m wsp_cl.edit alphaedit --s-dir S --stats STATS --threshold 1e-2 --l2 10 --out S_wspn   # ALTER-N
python -m wsp_cl.program_env --program programs/session_s0.5/program.py --s-dir S --stats STATS --out S_agent
```

```python
from wsp_cl import lora, operators
from wsp_cl.moments import Moments

_, S = lora.load_adapter("S")
factors, info = operators.ridge_map(S, Moments("STATS/newtask"), Moments("STATS/guard_practice"), s=1.0)
lora.save_adapter(factors, "S_ridge", like_dir="S", edit_meta={"operator": "ridge_map", "params": {"s": 1.0}})
```

The output dir has S's tensor names and shapes and loads with PEFT like S.

## Reproducing the paper

Names used below: **ss0** = LIBERO-PRO `libero_spatial_swap` task 0 (first new task), **gs1** = `libero_goal_swap`
task 1 (second new task); **S** = the gradient LoRA (seed 1000; second seed 2000); the reference arm of every paired
comparison is the base policy, arm name `v044`. Run everything from the repository root after `source env.sh`.
`A=$WSP_ARTIFACTS`, `O=$WSP_DATA_ROOT/outputs`, `P=$WSP_DATA_ROOT/probes`.

The costly steps can be skipped by taking their outputs from the release files (`ARTIFACTS.md`): training (steps 1,
3b), probe sets, layouts and plans, and evaluation (step 6); in particular the statistics can be recomputed from the
released per-episode records alone (step 7), without a GPU. Second moments (step 2, about 6 min per task on one GPU)
and most edited adapters (step 4, CPU) are not hosted and are regenerated.

| # | Step | Command | Output |
|---|---|---|---|
| 1 | Train the gradient LoRA (r = alpha = 32 on the 130 linear modules of the action expert; 938 steps, batch 16, lr 1e-4) | `CUDA_VISIBLE_DEVICES=0 bash scripts/train/train_lora.sh $A/datasets/ss0_guided3 $O/train/ss0_lora_s1000 938 1000` (seed 2000: `... ss0_lora_s2000 938 2000`; gs1: `$A/datasets/gs1_guided3 $O/train/gs1_lora_s1000 938 1000`) | `<OUT>/checkpoints/last/pretrained_model` |
| 2 | Record input second moments on the base policy (probe sets are release files) | `CUDA_VISIBLE_DEVICES=0 python scripts/moments/record_acts.py --role newtask --role guard_practice --role guard_practice_a` (gs1: `python scripts/moments/record_task2_acts.py --task gs1`) | `$P/acts/<role>/<module>.npz` (gs1: `$P/gs1/acts/`) |
| 3a | Training-time baselines: inputs | `python scripts/baselines/make_fisher.py --out $O/cltrain/fisher/fisher_guardprac_v044` (GPU); `python scripts/baselines/make_bases.py --energy 0.9 0.95 0.99 --out $O/cltrain/bases` (CPU); `python scripts/baselines/calibrate_lambda.py --l-ref 0.063` | Fisher diagonal, guard bases, lambda grid |
| 3b | Training-time baselines: training | `WSP_LEARNER='<json>' CUDA_VISIBLE_DEVICES=0 bash scripts/train/train_learner.sh $A/datasets/ss0_guided3 <OUT> 938 <SEED>` with the JSON of the table below | as step 1 |
| 4 | Edit the LoRA (CPU, about 36 s on 8 threads) | `python -m wsp_cl.edit <operator> --s-dir <S> --stats $P/acts --out <DST>`, operators in the table below; agent programs: `python -m wsp_cl.program_env --program programs/<session>/program.py --s-dir <S> --stats $P/acts --out <DST>` | PEFT adapter dir + `wsp_edit.json` (gs1: `--stats $P/gs1/acts`) |
| 5 | Held-out plans | `python scripts/eval/make_plan.py heldout --name ss0_heldout --manifest --against <ss0_practice.json>` (spare set: add `--set reserve --noise-group B`; gs1: add `--task libero_goal_swap:1`; practice pool: `make_plan.py practice --name ss0_practice --manifest`) | `$O/eval/plans/<name>.json` |
| 6 | Evaluate one arm on one plan (600 episodes, 3 processes on one GPU, resumable) | `CUDA_VISIBLE_DEVICES=0 bash scripts/eval/eval_arm.sh --arm v044 --plan <plan.json>`; `... --arm <NAME> --plan <plan.json> --adapter <DIR>`; then `python -m wsp_eval.evalrun export --arm <NAME> --plan <plan.json>` | `$O/eval/<arm>/heldout/{episodes.jsonl,summary.json,exports/<plan>.<sha12>.jsonl}` |
| 7 | Statistics (CPU) | `python scripts/analysis/paper_tables.py arms --records <exports...> --arms <ARMS...> --frontier paper --pair A:B --out <result.json>` | success-rate changes with 95% cluster-bootstrap intervals, frontier gain, paired differences |
| 8 | Two-task sequence ss0 -> gs1 | see "Task sequence" below | |
| 9 | Agent sessions | `harness/README.md`; the submitted programs are replayed by step 4 | |

Baseline learners for step 3b (`wsp_policy/learners/cl/`):

| Method (paper) | `WSP_LEARNER` | Notes |
|---|---|---|
| EWC | `{"learner":"cl.ewc","cfg":{"lam":752394.807,"fisher":"<fisher>.safetensors","fisher_sha256":"<sha256>"},"program":"guided3"}` | lambda = 2 c L_ref / P_S with c = 10 (grid c in {0.1, 1, 10}); `calibrate_lambda.py` prints the grid |
| O-LoRA-style | `{"learner":"cl.olora","cfg":{"lam":2.91e-4,"bases":"<bases_e0.9>.safetensors","bases_sha256":"<sha256>"},"program":"guided3"}` | c = 1 |
| InfLoRA-style | `{"learner":"cl.inflora","cfg":{"bases":"<bases_e0.95>.safetensors","bases_sha256":"<sha256>"},"program":"guided3"}` | A designed and frozen, only B trains |
| KL regularization | `{"learner":"cl.kl_anchor","cfg":{"lam":1.0}}` | velocity anchor to the base policy |
| Replay 20% | no learner: `train_lora.sh $A/datasets/ss0_guided3_rep <OUT> 1185 <SEED>` | 20% replay frames mixed into the training set |

Edit operators for step 4 (`python -m wsp_cl.edit --help`):

| Arm (paper) | Operator and arguments |
|---|---|
| ALTER-R(s), s in {0.3, 1, 3, 10} | `recipe --s <s>`; bit-exact alternative: `python -m wsp_cl.program_env --program programs/session_s3/program.py --entry build_ridge --arg <s> ...` |
| ALTER-N (AlphaEdit, published configuration) | `alphaedit --threshold 1e-2 --l2 10` |
| Guard null-space projection | `nullspace --energy 0.9` |
| RegMean | `regmean --alpha 0.9` |
| Ablation: time MLP in ridge / small mu (all at s = 0.3) | `recipe --s 0.3 --time-mlp ridge` and / or `--mu-rel 1e-6 --mu-ref system` |
| Scale update by 0.5 / 0.75 | `retain --alpha 0.5` / `retain --alpha 0.75` (or `scripts/train/scale_adapter.py`, which also writes the training manifest) |
| Truncate to rank 2 | `svd --k 2` |
| Agent sessions, as submitted | `programs/session_s3`, `session_s0.5`, `session_s4_a`, `session_s4_b` through `wsp_cl.program_env` |

`tests/test_programs.py` checks on toy statistics that `recipe` equals the submitted s = 3 program bit for bit, and
that the two ablation switches equal the two one-line changes of that program used in the paper.

### Paper tables

| Table | Rows | Steps | From this repository alone? |
|---|---|---|---|
| II (held-out success on ss0) | base, LoRA | 1, 5, 6, 7 | yes, given the training set (`ARTIFACTS.md`) |
| | EWC, O-LoRA-style, InfLoRA-style, KL, replay 20% | 2, 3a, 3b, 5-7 | yes; the replay training set is a release file |
| | KL + replay + 0.8 B | 6, 7 on the released adapter | evaluation only: the adapter comes from an earlier training run whose driver is not part of this repository |
| | null-space projection, RegMean, ALTER-N, ALTER-R(0.3) | 2, 4-7 | yes |
| | agent sessions | 4 (replay of `programs/`), 5-7 | yes for the replay; running new sessions needs `harness/` and an LLM agent |
| III (per-tier success) | same arms | 7 (`paper_tables.py arms` prints every tier in its JSON) | yes |
| IV(a) (other seed, tasks, held-out sets) | LoRA, ALTER-R(1), ALTER-N | 1-7 with seed 2000, the spare plan, and gs1 | yes |
| IV(b) (two-task sequence) | five strategies, two seeds | "Task sequence" below | yes |
| V (ablations) | ridge-program variants, strengths, data-free edits | 4-7 | yes |
| VI (resource use per session) | tool calls, wall time | read from the released session logs | no script: the numbers are counts in the logs |

The frontier gain (`--frontier paper`) is measured against 18 reference arms (`wsp_eval/frontier.py`): the base
policy, S, RETAIN scalings, a rank truncation, guard null-space projections, plain ridge maps, and three exploratory
arms (a magnitude mask, a top-k mask, a gated adapter) whose builders are not included. Their per-episode records
are release files, so the frontier itself does not have to be re-run.

Numbers will not match the paper to the last digit unless the released adapters and records are used: LoRA training
is bit-reproducible only on the same GPU model and library build, EGL rendering is not bit-reproducible with
multisampling, and a bit-exact edit needs the same numpy / scipy / OpenBLAS build with `OMP_NUM_THREADS=8`. The
bootstrap intervals depend on the comparison name (`paper_tables.py --name`; the paper's names are the defaults).
`scripts/analysis/paper_tables.py` is a re-implementation of the paper's analysis on top of the statistics module
that produced the paper's numbers (`wsp_eval/stats.py`); it has been tested on synthetic records only.

### Task sequence (Table IV(b))

Step 1 of the sequence is an ss0 adapter (S, ALTER-R(0.3) of S, or ALTER-N of S). Step 2 trains a new LoRA G for gs1
on top of the frozen step-1 adapter, optionally edits G, and concatenates the two into one rank-64 adapter.

```bash
STEP1=$A/adapters/ss0/lora_s1000                                   # or an edited adapter from step 4
CUDA_VISIBLE_DEVICES=0 bash scripts/sequence/train_step2.sh G_S_s1000 $O/sequence/train 938 1000 $STEP1
G=$O/sequence/train/G_S_s1000/checkpoints/last/pretrained_model
# second moments on "base policy + step-1 adapter" (about 19 GB)
CUDA_VISIBLE_DEVICES=0 python scripts/sequence/record_seq_acts.py --step1 S_s1000 --adapter $STEP1
python scripts/sequence/mix_guard.py --stats $O/sequence/stats/S_s1000 --out $O/sequence/mixed/S_s1000
python -m wsp_cl.edit recipe --s-dir $G --stats $O/sequence/mixed/S_s1000 --s 1 --out $O/sequence/G_edit    # ALTER-R
python -m wsp_cl.concat --first $STEP1 --second $O/sequence/G_edit --out $O/sequence/final                  # rank 64
```

| Strategy (paper) | Step 1 | Step 2 |
|---|---|---|
| never (LoRA only) | S | G, unedited |
| task 2 only | S | `recipe --s 1` on G |
| task 1 only | ALTER-R(0.3) of S | G, unedited |
| every task, ALTER-R | ALTER-R(0.3) of S | `recipe --s 1` on G |
| every task, ALTER-N | ALTER-N of S | `alphaedit --threshold 1e-2 --l2 10` on G |

Each final adapter is evaluated in one output dir on both held-out plans (ss0, then gs1; the 75 shared episodes
are reused), exported once per plan, and analysed with
`python scripts/analysis/paper_tables.py sequence --ss0 <exports> --gs1 <exports> --arms Q1 ... --pair Q3:Q1`
(arms named `<strategy>_s1000`, `<strategy>_s2000`).

## Hardware and time

Measured on one 40 GB NVIDIA GPU and a 96-core host:

| Step | Cost |
|---|---|
| LoRA training (938 steps, batch 16) | about 35 min; 14.3 GB allocated (about 16 GB in nvidia-smi); KL anchor about +30% time; EWC 15.5 GB |
| Second moments, three roles | about 3 min of forward passes plus about 2.5 min to load the policy; 3.8 GB on disk per role (float64) |
| Fisher diagonal (EWC) | about 12 min on the GPU; 1.2 GB |
| One edit of all 130 modules | about 36 s on 8 CPU threads (AlphaEdit about 2 min); a role's moments take about 3.8 GB of memory |
| Evaluation | about 12.3 GB of GPU memory per process, three processes per arm |
| Statistics | seconds to minutes on a CPU |

## Citation

```bibtex
@misc{li2026alter,
  title  = {Learn, Then Edit: {LLM}-Agent Weight-Space Programming for Continual {VLA} Learning},
  author = {Li, Zirui and Mao, Zhiqi and Wu, Dongming and Huang, Qihang and Ren, Yangang and Ma, Boyu and Liu, Ziwei and Lv, Chen},
  year   = {2026},
  note   = {Under review}
}
```

## License

MIT (see `LICENSE`). `wsp_policy/learners/lerobot_hook.py` contains a modified copy of one function of LeRobot
(Apache-2.0); the file says where. Third-party models and datasets (pi0.5 weights, LIBERO, LIBERO-PRO) keep their
own licenses.
