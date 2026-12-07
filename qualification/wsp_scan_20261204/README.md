# WeightCode SCAN: independent replay, mechanism ablation and gradient controls

This package records completed research on the public WeightCode SCAN checkpoint. It contains no private HeptaTrader prices, features or checkpoint tensors. The original public result was already reproduced in this project on 2026-11-27; the 2026-12-04 run is an independent confirmation plus new fixed ablations and training comparisons, not a first discovery.

The published edit changes 257 of 803,975 scalars and obtains **2,563/2,568 new-command exact matches (99.8053%)**, with **996/1,000 old-command exact matches**. Our information-matched follow-up substantially changes the interpretation of a weak training baseline: Adam restricted to the same 257 coordinates reaches **2,514/2,568 (97.8972%)** after receiving counterfactual supervision derived from the function queries used by the edit program. Both retain 996/1,000 old commands. The experiment supports this specific edit's effectiveness; it does not establish a universal advantage of editing over training or a future trading benefit.

## Identities and scoring

All sources and protocols are fixed in `PROVENANCE.json`, `protocols/` and `MANIFEST.json`. The WeightCode commit is `297c24db4b63c09a78d3552ac5f90865eaf95c9a`; its Hugging Face dataset is `Boom5426/WeightCode` at revision `4c27541829737b8a4c438634d12792043409706d`. The instance is `ncc5c260f` and the published editing session is `s9be29c2c302e4daa`.

The canonical base parameter digest is `9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc`; the published child is `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`. These are the author's canonical parameter digests, distinct from NPZ archive byte digests.

Exact match requires every labelled output position in a command to be correct; target `-1` positions are ignored. Every scored row has at least one labelled position. All model comparisons use the author's canonical NumPy forward. Torch CPU/CUDA parity gates run before training comparisons; the diagnostic parity checks are finite sample checks, not universal floating point equivalence proofs.

The public author test has historical exposure. It is a reproduction test throughout this package. The counterfactual follow-up further reports which command inputs were queried by the teacher. None of these results is labelled fresh blind.

## 1. Author replay and fixed component ablation

The author program transfers the `jump` embedding from known primitive embeddings, replaces the output row using known primitive rows, and sets an output bias with an old-command floor. It uses forward probes and program/grammar knowledge. This run made no model API calls and performed no gradient training to reproduce that program; original language-model program discovery is outside the measured replay cost.

The preregistered factorial experiment evaluated every subset of its three components, without selecting a new edit from the test results:

| Edited components | Changed scalars | New exact matches / 2,568 | Old exact matches / 1,000 |
|---|---:|---:|---:|
| None | 0 | 0 | 996 |
| Embedding | 128 | 0 | 996 |
| Output row | 128 | 0 | 996 |
| Bias | 1 | 600 | 996 |
| Embedding + output row | 256 | 0 | 996 |
| Embedding + bias | 129 | 2,044 | 996 |
| Output row + bias | 129 | 683 | 996 |
| All three | 257 | 2,563 | 996 |

Three fixed Gaussian controls use the exact changed coordinates and match each tensor's update norm. Seeds 1204/1205/1206 obtain new exact matches 22/0/3 and old exact matches 1/996/0. The result depends on the edit's structure, not merely sparsity or update magnitude. Single components with no gain can participate in a useful combination, so a research planner should retain rejected single-component candidates for bounded composition experiments while keeping adoption separate.

Sparse does not mean small: the bias changes by about 9.0943, or 4.3815 times the complete original bias tensor's norm. Old-command argmax retention does not imply unchanged probabilities: the full edit changes some old logits by 18.7678. The cached hidden-feature implementation was checked against the original forward on 64 evidence rows, with zero observed logit difference.

The five remaining errors were inspected only after the public result was observed. Their diagnosis is explicitly post hoc (`results/remaining_five_posthoc.json`). Counterfactual replacement by known primitives reproduces composition failures already present in the base. A single additional scalar bias cannot repair one of the cases because its two output positions require incompatible bias changes. This is a narrow obstruction for that scalar edit, not a proof that all weight editing fails.

## 2. The 65-experience gradient comparison

The initial cloud protocol compares eight fixed component subsets with eight Adam snapshots on the exact 257-coordinate support and eight full-model Adam snapshots. Each gradient family uses two learning rates and steps 10/30/100/300. Training sees the published single primitive example plus 64 old replay rows. Selection uses only the author's validation sets, with unchanged base eligible; both a joint gain criterion and a nonnegative-retention criterion are frozen before final evaluation.

All 16 Adam snapshots obtain zero new validation-command exact matches while retaining 997/1,000 old validation commands. Both selection rules choose the unchanged base for the gradient families. This is not evidence that Adam failed to learn the primitive: the base already gets the primitive 1/1 and replay 64/64, with canonical double precision mean token cross-entropy about 1.64e-8. In the follow-up, all 16 parameter snapshot hashes are reproduced exactly, and every snapshot still gets 1/1 plus 64/64. This closes the immediate implementation/primitive-fitting explanation of the zero compositional gain.

The information conditions are asymmetric. The numerical WSP program uses 15,195 forward rows: 13,203 generated old commands, 964 new/reference pairs, and 64 replay rows. The Adam baseline only loops over 65 labelled experiences. Therefore this comparison cannot support an equal-data or equal-total-cost superiority claim.

## 3. Counterfactual-information gradient follow-up

The exploratory follow-up protocol was frozen before its new candidate training. It reuses the same public command-generation and replacement logic: 964 new commands, 964 reference commands, and 13,203 old teacher queries. New pseudo targets come from base predictions on the reference commands, with the known primitive output class replaced by `I_JUMP`. Old pseudo targets are the base's own predictions. No grammar interpreter produces new oracle labels. Teacher errors can propagate.

Four deterministic trajectories use the previously specified learning rates, each for 300 steps, with snapshots at 100 and 300. A 128-row batch contains 64 new pseudo examples, 56 old teacher examples and eight published experiences. Sampling uses a fixed seed and the same index sequence in every trajectory. There are eight new gradient candidates and 1,200 new optimizer steps total. The 257-coordinate family receives the published edit's support; this is shared structural information, not a newly discovered support.

Selection maximizes gain on new **unqueried** validation commands plus full old validation gain, with the same retention alternative and no-op tie rule. Selected IDs are serialized before final evaluation. The resulting public test scores are:

| Model selected from validation | Changed scalars | All new / 2,568 | New unqueried / 2,269 | Old / 1,000 |
|---|---:|---:|---:|---:|
| Base | 0 | 0 | 0 | 996 |
| Published WSP | 257 | 2,563 (99.8053%) | 2,265 (99.8237%) | 996 |
| Adam, same support, lr .01, 300 steps | 257 | 2,514 (97.8972%) | 2,219 (97.7964%) | 996 |
| Adam, full model, lr .0001, 300 steps | 753,735 | 2,234 (86.9938%) | 1,935 (85.2799%) | 996 |

The same-support gradient result is strong once it receives the counterfactual signal. The fixed WSP program remains ahead on this checkpoint and finite grid. These results do not establish that all optimizers, schedules or training objectives are weaker. Matching queried function information also does not equate all optimization information or the cost of constructing the original language-model program.

Input exposure is explicit: 335 of 2,569 new validation commands and 299 of 2,568 new test commands were among the queried inputs; all 1,000 old validation and 1,000 old test inputs were queried. Their ground-truth labels were not used to generate teacher targets, but this is transductive input exposure. The unqueried subset removes those exact inputs; it is still not a new independently held-out cohort.

## Costs and infrastructure outcomes

| Measured work | Seconds | Scope |
|---|---:|---|
| Published numerical editor replay | 312.9166 | NumPy program execution in the first cloud run; original LLM search excluded |
| Four 65-row Adam trajectories | 18.3588 | 1,200 steps, 78,000 forward and 78,000 backward rows |
| Counterfactual teacher generation | 124.1335 | 15,131 function-query rows |
| Four counterfactual Adam trajectories | 27.7064 | 1,200 steps, 153,600 forward and 153,600 backward rows |
| Reconstruct and diagnose previous trajectories | 28.1046 | Follow-up audit work, separate from new training |
| Complete counterfactual script | 644.8366 | Setup, teacher, audit, training and canonical evaluation; archive compression follows |

The cloud environment was a single Tesla T4, Python 3.13.16, NumPy 2.4.6 and Torch 2.14.1+cu130; TF32 was disabled. Canonical scoring and the numerical edit use CPU work inside that allocation. Training time, complete process wall time, accelerator allocation time, FLOPs and monetary cost are different quantities. This package reports the measured boundaries and does not infer total cost superiority from absence of backpropagation.

The first launch failed before training because the author's requested file-size limit exceeded the cloud hard limit. The v2 infrastructure correction takes the stricter of the existing and requested limits without changing numerics. The first attempted follow-up on the old binding remained `unknown` after the endpoint disappeared. It was not redispatched or rewritten as success. The completed follow-up used a fresh runtime/job identity and the same frozen numerical protocol. Complete artifacts were fetched with digest verification before runtime release; release itself is operational, not a scientific result.

## Reproduction and offline verification

Run the inexpensive audit without dependencies beyond Python:

```bash
python qualification/wsp_scan_20261204/verify_evidence.py
```

It verifies file identities, recomputes counts and paired retention from compact row-correctness bitmaps, reconstructs both selection rules, and checks step/row/cost definitions. The cloud bitmaps were independently computed from the full saved token predictions; their target bytes match the local ablation targets exactly. Full prediction-array digests and archive digests are included. This audit does not rerun the model forward.

For model reproduction, clone the pinned WeightCode repository, use its locked environment and run its author command:

```bash
git clone https://github.com/Gen-Verse/WeightCode.git
git -C WeightCode checkout 297c24db4b63c09a78d3552ac5f90865eaf95c9a
cd WeightCode
uv sync --locked
uv run weightcode --threads 4 reproduce scan --out /absolute/path/scan_reproduction
uv run python /absolute/path/executed_sources/scan_mechanism_ablation.py.txt --root /absolute/path/scan_reproduction --out /absolute/path/new_ablation
```

The cloud scripts in `executed_sources/` are the exact executed bytes, archived as text rather than retrospectively reformatted. Copy a script into a new empty working directory and run it with a CUDA-capable Python containing compatible NumPy and Torch. Each has fixed source/model identities, fail-closed parity checks and a fixed grid. The counterfactual fresh-runtime script reconstructs the verified public prior if its old path is absent. It never requires private trading inputs or a language-model API. Host-level time and output limits must be supplied by the executor as in the frozen protocol.

Original source: [WeightCode repository](https://github.com/Gen-Verse/WeightCode), [paper v2](https://arxiv.org/html/2611.25476v2), [SCAN](https://github.com/brendenlake/SCAN). Numerical claims in this document are supported by this package's result files and the offline audit. Applying these findings to Hepta Neuron requires separate checkpoint, objective, data and native-admission evidence.
