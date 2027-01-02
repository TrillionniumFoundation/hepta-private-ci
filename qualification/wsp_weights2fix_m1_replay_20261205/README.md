# Weights2Fix m1: a complete fixed-program replay and preservation check

The author's ten fixed weight-edit instructions improve the low-light CRACK500 test mean Dice from **58.115394 to 62.564660**, a **4.449266 percentage-point gain**. The same edited checkpoint reduces the clean test mean Dice from **68.022130 to 61.916243**, a **6.105886-point loss**. Both conditions were fixed in the execution plan before any real image forward; every result is retained.

This is an actual replay of a released model and the author's published program on the original 348 validation and 1,124 test image/mask pairs. It is **not a new blind benchmark, a new GPT/Claude agent search, or a new training run**. The model and edit program had already been selected and evaluated by the authors on this exposed public task.

## Complete results

Mean Dice (mDS) and mean IoU are per-image means, expressed as percentages. Both-empty images score 100. The original model is evaluated at fixed thresholds 0.50 and 0.95 from the same probabilities; the edited model uses 0.50. The 0.95 value is pinned from the author's existing threshold-control artifact, not selected using this replay.

| Split | Input condition | Model | Threshold | mDS (%) | Mean IoU (%) |
|---|---|---|---:|---:|---:|
| val | clean | Original | 0.50 | 74.962602 | 62.261093 |
| val | clean | Original | 0.95 | 75.098608 | 62.451406 |
| val | clean | Fixed author edit | 0.50 | 69.100772 | 55.009621 |
| val | lowlight | Original | 0.50 | 64.706268 | 50.712141 |
| val | lowlight | Original | 0.95 | 65.256953 | 51.364644 |
| val | lowlight | Fixed author edit | 0.50 | 70.246365 | 57.092885 |
| test | clean | Original | 0.50 | 68.022130 | 53.562469 |
| test | clean | Original | 0.95 | 68.111178 | 53.674601 |
| test | clean | Fixed author edit | 0.50 | 61.916243 | 47.135454 |
| test | lowlight | Original | 0.50 | 58.115394 | 43.318930 |
| test | lowlight | Original | 0.95 | 58.600257 | 43.847506 |
| test | lowlight | Fixed author edit | 0.50 | 62.564660 | 47.994899 |

All eight fixed paired comparisons are below. Each gain averages the exact per-image Dice differences. Positive/negative/tied counts refer to images, not pixels. No population confidence interval is claimed for these exposed, spatially related public image crops.

| Split | Condition | Original threshold | Edited minus original (pp) | Improved images | Declined images | Exact ties |
|---|---|---:|---:|---:|---:|---:|
| val | clean | 0.50 | -5.861831 | 85 | 262 | 1 |
| val | clean | 0.95 | -5.997836 | 81 | 266 | 1 |
| val | lowlight | 0.50 | 5.540098 | 278 | 68 | 2 |
| val | lowlight | 0.95 | 4.989412 | 273 | 73 | 2 |
| test | clean | 0.50 | -6.105886 | 357 | 763 | 4 |
| test | clean | 0.95 | -6.194934 | 337 | 783 | 4 |
| test | lowlight | 0.50 | 4.449266 | 863 | 253 | 8 |
| test | lowlight | 0.95 | 3.964403 | 850 | 266 | 8 |

Raising only the original model's threshold recovers **0.484863 points** on the low-light test set. The fixed edit remains **3.964403 points** ahead of that control. Its clean-condition degradation therefore remains part of the main result; target-condition improvement does not imply preservation of the original operating condition.

On the low-light test set, precision changes from 51.767869% to 62.712288%, while recall changes from 81.074442% to 73.503378%. On clean test images, recall falls from 78.575910% to 58.067862%. These measurements describe the fixed program's tradeoff and do not identify a unique causal mechanism for its three changed parameter regions.

## What was actually edited

The original model has **157,117 F32 parameters**. The fixed program changes **325 existing F32 words** and adds **six stem biases**, producing 157,123 parameters:

- 324 weights in the final skip-input slice of `up1.conv.0.weight`;
- the scalar `head.2.bias`;
- six newly introduced `stem.0.0.bias` values.

The ten instructions are executed in the author's exact order through the pinned `edits.replay` and sandbox implementation. In particular, the skip slice is multiplied successively by 1.4, 1.5 and 1.5; these operations are not replaced by a single ideal-real multiplication. The new stem bias uses the author's fixed three-channel offset and convolution sums. The program therefore includes a small structural change, rather than only replacing pre-existing parameter words.

Every other original tensor word is preserved. The portable checker independently reads the original and edited PyTorch ZIP storage records using a restricted metadata parser: it imports no Torch, creates no tensors and executes no neural code. It verifies all **314,240 original-plus-edited F32 words** against the recorded tensor hashes and reconstructs the exact 325-word patch plus six added words. See `EXACT_PARAMETER_PATCH.json`.

The ten-instruction program was replayed once for the unlabelled probe and once for the complete quality evaluation. This is two executions of the same fixed program, not two searches or two selected candidates.

## Sources and identities

The author source is fixed at [weights2fix commit 02ce9b42f194fda3c2d5d889fbd02bcf60b73940](https://github.com/aishaajmal-sydney/weights2fix/tree/02ce9b42f194fda3c2d5d889fbd02bcf60b73940). Twenty source/model/config/result files were acquired from that revision and checked using both Git blob identities and SHA256. The paper is [Weights2Fix, arXiv:2612.05434v1](https://arxiv.org/html/2612.05434v1).

The configuration names **Claude Opus 5.5** as the original editing agent. The original checkpoint's training code uses Adam, and its configuration specifies 80 epochs. The published edit log reports **29 evaluations, 174 search images, 174 check images and 44.2 minutes** for the adaptation search. Those are author-recorded costs; this replay does not independently reproduce that search, its language-model reasoning, API billing, or initial training.

| Object | Bytes | SHA256 |
|---|---:|---|
| Author original checkpoint | 668,579 | `db65e384a496c12ffc325d2b4f0c32436ec1adea4b0fa7d938d1dae40f531b07` |
| Serialized fixed edited checkpoint | 672,885 | `7d31a2ae5ef69df7630f6f929796d866a721629262d3bb5a0402beefbe931c23` |
| Complete quality result | 187,307 | `2471b66a0367f640294adfea0482e0a66338d0bd15e0198a2a0bd662b49fe7f6` |
| Independent count audit | 6,847 | `09c0e3771b910fd6c3a453ced0fa6fde87309ed561aab2eedc4f452f8eef2975` |
| Original transport evidence ZIP | 3,431,441 | `c0ed86327153922186b9d15da9455a72893e34ec67cb11583584418190a3023d` |

The original checkpoint's Git blob identity is `b8b04dd67261b771396d5995518d3324e82c16c0`. The table's SHA256 is independently checked by the archive verifier; the full source/data identity chain is in the capture receipts.

## Exact data and preprocessing contract

The data comes from the public CRACK500 archive linked by the [original pavement-crack-detection repository](https://github.com/fyangneil/pavement-crack-detection). Its public Drive file identifier is `13_vDYl54Mrd34dddX9w4ppAEiuWv4MlD`.

The observed outer ZIP length is **1,980,983,618 bytes**, with Last-Modified **2025-02-17 02:58:01 GMT** and no ETag. Only the exact central-directory ranges, three split-list members and validation/test crop ZIP members were fetched. No SHA256 of the un-fetched whole outer archive is claimed.

The original split-list byte order is retained: 1,896 train rows, 348 validation rows and 1,124 test rows. Training images were not downloaded or used. Both selected crop archives and all **2,944 image/mask members** passed their ZIP CRC and individual SHA256 checks. The three lists, complete range receipts, compressed/uncompressed member identities and ordered-pair hashes are in the archive.

Images are resized to 448×448 using the author's RGB linear interpolation; masks use grayscale nearest-neighbour interpolation followed by the author's positive-mask rule. Input normalization uses the pinned ImageNet mean and standard deviation. Low light uses the exact author gamma 1.8, brightness 0.45, Gaussian-noise standard deviation 6 and JPEG quality 70 transformation, with full-list seed/index pairs **validation 0, test 2**. The clean and low-light conditions share each original truth mask.

Before real image inference, 16 unlabelled image transformations matched the author's batch implementation bytewise. During the quality run, **all 1,472 images and all 1,472 masks** were separately checked against the pinned author's file-based loader. Streamed decoding therefore does not silently substitute a different preprocessing protocol.

The execution used Python 3.14.4, Torch 2.13.0+rocm7.14.0, NumPy 2.4.1, PyYAML 6.0.3 and an isolated OpenCV 5.1.0.95 wheel (`cv2.__version__=5.1.0`). The existing venv was not modified. The wheel's ZIP CRC, RECORD hashes and all installed files were checked. The author's dependency binaries are not pinned, so equivalence to the original binary environment is not asserted.

The clean validation baseline reproduces the author's **74.96260218046456** exactly at displayed precision. Across the seven available clean/low-light source values, the largest absolute mDS difference is below **0.000137 percentage points**. This is close numerical reproduction, not universal bitwise identity.

## Execution, cost and independent checks

The fixed quality plan is `958827fd5dc28ff45af566574230a7f5ae33a724fa23b00990a4d65b0124e9a5`; its evaluator source is `9ae54b0e49ccff936b05d123aa5528d5d64769b64d4e652cf6122b4049772a05`. They were sealed before the first real image forward. No condition, threshold, model or checkpoint was dropped because of its result.

| Measured phase | Observed wall time | Model forwards |
|---|---:|---:|
| Failed initial large-range capture | 76.984 s | 0 |
| Successful 4 MiB-range transport successor | 244.303 s | 0 |
| Isolated public OpenCV acquisition and verification | 22.540 s | 0 |
| Unlabelled preprocessing / synthetic shape probe | 2.669 s | 10 synthetic |
| Complete fixed quality menu | 126.795 s | 5,888 real |
| Independent full count/provenance audit | 0.542 s | 0 |
| Evidence packaging | 0.312 s | 0 |

The actual total is **5,898 model forwards**, all CPU, with zero training steps and zero new agent-search calls. The full quality phase used 115.461 CPU seconds, one CPU quota and a 2 GiB memory cap; peak RSS was 794,204 KiB. GPU visibility was disabled. The small CPU replay completed within its fixed 600 CPU-second budget. Earlier unresolved cloud or transport operations retain their original identities and status.

Within the quality run, the ten fixed edit instructions took 0.026688 seconds. That figure excludes the author's original 29-evaluation search, original training, data acquisition, model construction and the full evaluation. It must not be quoted as the end-to-end cost of discovering a repair or as a speed ratio against training. This fixed replay contains no newly trained comparator.

Every forward has a durable STARTED record before the call and a separate RETURNED record. The independent standard-library audit passed **167,128 checks**, including all 5,888 exact tuples, 11,776 journal records, truth-count consistency, threshold nesting, image-wise TP/FP/FN, all 12 aggregate groups, all eight paired comparisons and final source/data/dependency rehashes. No predictions or truth-mask pixels were independently recomputed by that count audit; hashes bind those arrays, while counts support the exact arithmetic.

The portable archive verifier additionally checks checkpoint storage words and rebuilds all 53 retained original files, including the two checkpoint files. Its observed first execution passed **78,149 checks**. It does not pretend to rehash the large source image ZIPs that are intentionally not duplicated in this repository.

## Failures, storage and replay

The initial large-range transfer failed after three split lists and a 16,709,130-byte partial validation crop file. Its exception, byte counts, partial identity, source and plan remain unchanged. A separately sealed successor used fixed 4 MiB ranges, reusing only the three hash-verified list files; the successful capture observed zero retries. An earlier ROG launch remains UNKNOWN and was not reissued. The complete chronology and later read-only transport errors are documented in `PROVENANCE_AND_FAILURES.md`.

Run the portable checks from this directory with Python 3.11 or later:

```sh
python3 -B reconstruct_artifacts.py
python3 -B verify_bundle.py
```

To materialize the original files, pass a new destination directory to `reconstruct_artifacts.py`. Large JSONL ledgers are grouped by split/condition/model with exact original line positions. The two Torch ZIPs are stored as native archive records grouped by named module or stage. Reconstruction restores their original local headers, payloads and central directory exactly. Every Git blob remains at most 512,000 bytes; no repository limit or allowlist is changed.

The original transport ZIP remains available at the isolated research host with its SHA256 above; its identity is provenance, not a claim that a different zlib version will recompress it identically. The reviewable scientific originals themselves are restored byte-for-byte.

## Relevance to Hepta's weight-editing objective

This released program demonstrates useful gradient-free adaptation of a real checkpoint in a narrow, known domain. It also supplies a concrete retention failure on the same original images under the clean condition. Its agent used labelled evaluations and known network structure; it did not prove the optimality of its edit or the absence of harmful changes elsewhere.

The practical requirement is therefore to bind an edit to explicit target and preservation objectives, evaluate the complete fixed cohorts, and retain the original candidate when the full acceptance condition fails. This public reproduction contributes evidence about that requirement; it does not qualify a trading model, a new NDU contract or a live deployment.

