# Source audit: Weight-Space Programming as Knowledge Editing

Client date: 2026-12-25. No model download or experiment execution was performed during this preparation.

## Source identity

- Paper: https://arxiv.org/abs/2612.36214 (submitted 2026-12-22).
- Official source: https://github.com/aip-hd-research/wsp_for_ke
- Inspected commit: `db1e0a38b067c41389243eae8ba3b708300ddb5d`.
- Commit date returned by GitHub: 2026-12-19T00:56:02Z.
- Commit tree: `c4eed7a47a7e4f7a5c5cadcdb8740e0a1a53b800`.
- Recursive inventory was not truncated and contained no `AGENTS.md`.
- 22 selected source files were fetched through the GitHub connector. Their exact Git blob SHA-1 values were verified locally; SHA-256 values and sizes are in `source_integrity_receipt.json`.
- Upstream license is MIT and is included unchanged. The upstream notice still contains `<AUTHORS>`; that text was preserved, not invented or repaired.

## Important correction: the final Writer and AND-reader use backpropagation

The paper studies gradient-free agent sessions, but its final consolidated methods have a different computation contract.

`upstream/src/ke/writer.py`:

- `Writer.fit` begins at line 113.
- A target residual `delta` has `requires_grad=True` at line 136.
- Adam is created at line 154.
- `loss.backward(); opt.step()` is at line 166.
- The final update is a rank-one write into GPT-2's `mlp.c_proj.weight`; the target-vector fitting is not gradient-free.
- `upstream/src/ke/config.py` selects writer layer 13, 25 optimization steps, learning rate 0.5, and KL terms on negative contexts and an essence prompt.

`upstream/src/ke/and_reader.py`:

- `widen_mlp` at line 11 appends a new neuron; this is an architecture extension, not reuse of an untouched fixed architecture.
- `_fit_gate` uses a covariance solve to obtain candidate directions, then fits the gate coefficients with Adam and backward at lines 145-152.
- `_payload` creates a trainable residual at line 181 and Adam at line 182, and invokes backward repeatedly at lines 208, 215, 224 and 231.
- The reader defaults to GPT-2 XL layer 47. Config specifies 300 gate-fitting iterations and up to 30 payload iterations.

Therefore neither `Writer` nor `WriterAND` can honestly be presented as a pure-forward Pythia-14M reproduction. Porting the architecture and replacing these optimizations would create a new method that requires separate evaluation.

## Official forward-only path

The same source release contains Pythia-14M baselines in `upstream/experiment1/baselines.py`.

### TP0: `template`, lines 34-62

The function is decorated with `torch.no_grad`. It obtains the normalized MLP input of the edit prompt, selects the last-layer neuron with the smallest output-column norm, writes an input detector and bias, and sets the output column in the direction of the target-minus-original unembedding vector. Ten fixed logarithmically spaced output scales are evaluated by forward passes. The smallest reaching a fixed one-nat target margin is chosen; if none succeeds, the highest-margin scale is retained and `no_window` is reported. Official thresholds are 0.9 and 0.5.

### TP0+: `template_plus`, lines 147-170

This function is also decorated with `torch.no_grad`. It uses positive and negative MLP inputs, a ridge-regularized covariance solve for a linear discriminant, a gate threshold of 0.5, the same neuron-selection rule, and the same ten-scale grid. The first scale reaching the one-nat target margin on at least 80% of positives is chosen. It uses forward activations and linear algebra; it does not call an optimizer or backward.

The released `--stage tp0` command also runs a gradient baseline, and `--stage plus` runs other gradient-based methods. The prepared job therefore invokes `template` and `template_plus` directly, preserving their upstream source bytes.

## Exact-paper dataset blocker

`experiment1/config.py` hard-codes hashes for `items_v2.jsonl`, `probes_v2.jsonl` and `neighbourhood_v2.jsonl`. Those frozen data files are absent from the inspected complete repository tree. `experiment1/items.py` regenerates them only after processing Pile validation data and additional prior-generation inputs: line 506 opens `V1_ITEMS`, and line 748 opens `V1_NEIGH`. The CLI accepts these inputs but does not supply them. The preparation does not disable hash checks or synthesize replacement files under the original frozen names.

Full original data requirements include:

- Pythia-14M revision `cf967c0a9a04383db6f7b1108d86b2962634b4ac`.
- `NeelNanda/pile-10k` revision `127bfedcd5047750df5ccf3a12979a47bfa0bafa`.
- `EleutherAI/pile_val_test` revision `05b327037e6301f256d8df32193756edc4c8e3bd`, `val.jsonl` with SHA-256 `dbbc4c90f3390e429047a10f02c85516027cf46a95f40aeecff4acf2bc721450`.
- NLTK English stopwords and the missing v1 selection/neighborhood inputs.

The prepared small run is explicitly an independent mechanism reproduction, not a claim to reproduce the paper's 30-item table or autonomous agent performance.

## Prepared bounded cloud job

`pythia14m_tp0_same_support_bp_job.py` embeds six exact upstream source files, their Git blob hashes, and the MIT license. It is less than 262144 bytes, has a 560-second hard deadline, and writes eight top-level artifacts on success. The isolated `work/` directory holds downloaded model files and extracted source; it is not an output artifact.

The default run downloads the public model at the exact revision above. It does not download Pile or call any model-provider API. A fixed six-task fixture is embedded and written before any evaluation. Its train, development-preservation, test-prefix and test-preservation inputs are distinct. All tasks are intentional next-token counterfactual editing tests. They are not a test of broad language capability or Hepta NDU.

Methods are the original checkpoint; both official TP0 thresholds; official TP0+; reversed and tensor-wise norm-matched random TP0+ controls; and a separately implemented same-support BP baseline. The BP baseline begins from the unedited checkpoint and updates only the same neuron's 128 input coordinates, one bias, and 128 output coordinates. It uses fixed Adam learning rate 0.05 for exactly 32 steps, positive-target NLL plus unit-weight negative KL, with no test-based tuning or early stopping.

Each candidate records synchronized wall time, forward calls, input-token counts, and backward calls. Autograd calls are rejected outside the BP branch. The selected method is fixed using development metrics before any held-out scores are read. Every applied candidate is checked for unchanged values everywhere outside its allowed support and exact restoration of the full in-memory checkpoint on rollback. Patches are stored as original/new float32 slices with indices in a single compressed NPZ file.

The script uses existing PyTorch/Transformers by default. `--install-deps` is an explicit option for a missing or incompatible runtime and installs only the four small pinned Hugging Face dependencies, not PyTorch. Original full requirements are retained in `upstream/requirements.txt` for reference. Versions actually used are reported in the result.

Example invocation after review:

```bash
python pythia14m_tp0_same_support_bp_job.py --output /tmp/wsp_tp0_run_01 --deadline-seconds 560
```

An existing local model can be supplied with `--model-dir`; in that mode the receipt accurately records that its revision was not independently verified by the job.

Artifact names for the compute plan:

1. `source_receipt.json`
2. `fixture.json`
3. `protocol.json`
4. `model_receipt.json`
5. `results.json`
6. `patches.npz`
7. `patch_manifest.json`
8. `artifacts.json`

On failure, `failure.json` records the exception instead of reporting success. Syntax and source integrity were checked locally; runtime/model execution remains for the approved compute job.
