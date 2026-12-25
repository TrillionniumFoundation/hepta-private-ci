# WeightCode SCAN: fixed published-program replay

This protocol is fixed before this study executes the published update program or either model. It is an independent experiment, with no reuse of the identities or unresolved effects of PFT R2 or R3. The known target results are replication targets, not newly predicted discoveries.

## Question and sources

Can the public `weightcode reproduce scan` computation recreate the published edited parameters and paired test outcomes using its original program and inputs, without another language-model call?

The immutable inputs and byte hashes are in `SOURCE_BINDINGS.json`. The reviewed upstream is [Gen-Verse/WeightCode at 297c24db4b63c09a78d3552ac5f90865eaf95c9a](https://github.com/Gen-Verse/WeightCode/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a). Model and session files are from [Boom5426/WeightCode at 4c27541829737b8a4c438634d12792043409706d](https://huggingface.co/datasets/Boom5426/WeightCode/tree/4c27541829737b8a4c438634d12792043409706d). SCAN raw files are fixed to [c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f](https://github.com/brendenlake/SCAN/tree/c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f). The corresponding paper is [arXiv:2611.25476v1](https://arxiv.org/abs/2611.25476v1).

Reviewed execution paths include `examples/scan.py`, `examples/replay.py`, `examples/fetch.py`, `sandbox/program.py`, `harness/program.py`, the actual published `centroid_meanrow_floor.py`, and the instance's actual `forward.py`. No upstream agent skill is installed or executed. No LLM or external credential is required.

## Scientific scope and numerical contract

The 803,975-parameter SCAN encoder already has known pretrained weights. The published program replaces one jump embedding row, one output row, and one bias, with an expected total of 257 changed scalar values. The mechanism uses the walk/look/run centroid and the original network's identity margins. This tests execution of a previously discovered update program. It does not reproduce the LLM's discovery process, infer historical weights from input/output boundary conditions, solve an FBSDE, train a full LLM, or establish decentralized training efficiency.

The stored model parameters are FP32. The exported reference forward converts parameters and intermediate computations to FP64 and converts final logits to FP32. Patch application is `float32(float64(parent) + float64(delta))`. The replication reports this precise contract; it does not describe the computation as native FP32 inference. NumPy is locked to the upstream `uv.lock` version 2.5.4. Linux x86_64 CPython 3.12, 3.13, or 3.14 uses a separately hash-pinned compatible wheel; the actual Python, NumPy, BLAS, architecture, and resource observations are recorded.

The program is given the original model, layout, forward function, and recorded training experience. It generates the complete grammar, uses all jump-free grammar inputs to compute a model-derived margin floor, and evaluates every eighth generated jump composition. Generated input commands can overlap the held-out input universe. The final test labels are used only by the evaluator, after the update. Therefore the result is not evidence of generalization to entirely unobserved input strings. The final report counts the actual input-set overlaps without modifying the program or selecting another candidate.

## Procedure and fixed acceptance conditions

1. Verify the source archive, all selected HF files, HF checksum manifest, seven SCAN files, NumPy wheel, and embedded instrumentation/protocol hashes before use. Extract only regular upstream package files and license/configuration records; do not extract or invoke the agent skill.
2. Create a private temporary environment with only the pinned NumPy wheel. Keep source, input data, environment, and original session metadata outside the artifact directory.
3. Call the official `weightcode.examples.scan.run` once, using its `UnisolatedRunner` for the reviewed, hash-pinned program. Retain the official 300-second program deadline, four BLAS threads, eight GiB address-space cap, and 256 MiB per-file cap. The whole cloud job is limited to 600 seconds on Colab CPU or 2,400 seconds on Kaggle CPU. An explicitly labeled local fallback may run under the same finite limits if the cloud route is unavailable.
4. For the official primary replay, instrument only output observation: copy the returned child and the four official prediction arrays (base/child on new/old) from their existing computation. Do not add primary model calls, alter labels, change the candidate, change numerical precision, or tune to results. Verify the assembled test-array canonical hash independently.
5. Reopen saved weights and predictions, recompute their canonical identities and exact-match counts, and compare to the official summary. Count exact scalar changes from the known parent. Preserve full per-row evidence and the generated child even when the published target fails to match.

The fixed strict replication targets are:

| Quantity | Target |
|---|---:|
| Canonical parent SHA256 | `9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc` |
| Canonical child SHA256 | `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0` |
| Canonical test-array SHA256 | `32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a` |
| Model scalar count | 803,975 |
| Changed scalar count | 257 |
| New exact-match correct | 0 → 2,563 of 2,568 |
| Old exact-match correct | 996 → 996 of 1,000 |

The per-row fixed/broken counts are measured, not assumed from unchanged aggregate old accuracy. NPZ container SHA256 is recorded separately from the canonical parameter hash. Matching accuracy with a different canonical child is reported as a numerical/parameter replication mismatch. Failure, timeout, or missing artifacts never counts as successful reproduction. An uncertain cloud submission is reconciled with its original identity and is not silently retried under a new key.

## Fixed mechanism ablations and time gate

After saving the primary result, evaluate two predetermined ablations, in this order: (1) original parent with only `tok_emb.weight` replaced by the published full child's tensor, expected 128 changed scalars; (2) original parent with only `head.weight` and `head.bias` replaced, expected 129 changed scalars. All other parameters remain the original parent. Each ablation uses the identical 3,568 test rows, FP64 reference forward, and previously computed base predictions. Save its parameter hash, child weights, all predictions, and independently counted exact-match/fixed/broken results. These candidates are not fitted or selected using the test results.

Each ablation adds one forward evaluation of the 3,568 inputs. The start gate uses time alone: the remaining science-process budget must exceed `max(30 seconds, 0.75 * observed primary paired-readout seconds + 10 seconds)`. Otherwise record `not_run_budget_gate` without running it. The order and gate do not depend on accuracy or child hashes. An outer timeout preserves the already saved primary result and any completed ablation; partial work is not called complete. Download/environment preparation, the full program (including all unlabeled model queries), primary readout, and each additional ablation are timed separately, alongside total wall time.

## Evidence and licensing

Required top-level outputs are `reproduction_result.json`, `submitted_source.json`, `artifact_manifest.json`, and `science_artifacts.zip`. The archive retains the child weights, paired per-row arrays, independent verification, official readout, actual program logs/deltas, environment observations, provenance, and licenses. Failure produces `failure.json` plus every artifact completed so far. Source/input directories, dependency environments, credentials, and raw historical session metadata are excluded from public outputs.

The upstream source uses the MIT license; SCAN uses the BSD three-clause license. Both original notices accompany distributed source or derived-data artifacts. The package and results are published to the user's research repository, with provider account names and account paths omitted from public receipts.
