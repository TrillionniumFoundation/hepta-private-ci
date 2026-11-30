# Independent transfer of one-caption COCO edits

An unchanged candidate reranker transferred to a fresh panel of 1,024 COCO validation photographs and 5,120 official captions. Each of 128 edit requests provided one image and its lowest-ID caption. For the 128 images we removed this exact supplied caption and measured whether one of their *other* independently annotated captions reached the first five. At fixed protected reverse rank K=1, the bilateral towers alone scored 1.56% and the added equity-shaped reranker scored 11.72%, an absolute gain of 10.16 percentage points (paired image bootstrap 95% interval 6.77–14.06). Protecting the entire reverse top five reduced the equity result to 6.51%, a 4.95-point gain (2.60–7.55). The controls support the compact continuous reranking mechanism. They offer no consistent advantage specific to the equity function.

## Sources and separation

The same public 5,000-image COCO val2017 release supplied the original price towers and the new panel. Freeze SHA256 is 6aa5e448894f7d82095aba886295bb64dc3436127be24c4272d8a67cb3c0da89. The nested chart of image identity by SHA256 order of the string `hcsn-coco-037661:{image_id}` is:

| Zero-based image positions | Images | Role |
|---|---:|---|
| [0,2048) | 2048 | Original training, including both 1024 semantic representation fit and 1024 original proxy calibration subsets |
| [2048,2304) | 256 | Older development |
| [2304,3328) | 1024 | Previous mixed semantic benchmark, 5125 captions; used here solely for old-run reproduction |
| [3328,3840) | 512 | Independent repeat, 2561 captions; the unrelated visual-wall study had already used these photos |
| [3840,4864) | 1024 | Frozen primary replication, 5120 captions; none used in the above sets |

Only image IDs and annotation IDs/owner IDs were used to select and bind the roster before new measurement. In each panel sort the first 512 image IDs by SHA256 of `hepta-view-1130:{image_id}`, take 128, and supply their lowest official annotation ID. We retained the original eligibility rule and all three original tower seeds, 17, 41 and 73. No other caption was used to decide what to enroll. The dataset preparation stage must construct ground truth and text tokens. Scoring in `replicate.py score` takes the four blind arrays `images/captions/image_ids/caption_ids`, fixed request/seed-caption metadata, old training validation archive and fixed state. It never loads the new owners array. It writes a hash-bound rank artifact with the complete tie group through rank 10. Only the separate evaluation stage joins held labels.

We fetched all 1,024 primary JPEGs from the official COCO S3 endpoint, 164,750,076 bytes. The exact original-byte SHA256 for each is in `novel_jpeg_sha.tsv`; its hash is cd2f809625ee11c39bc12f2bc45121b59eebd3d2b932a4f49b523bb45a063c0c. The three source ledgers jointly cover 4,864 unique IDs and 4,864 distinct JPEG SHA256 digests. `verify.py --official-captions` checked every image-caption relationship against official captions_val2017.json (SHA256 afe3b30e403dd7f228e2373023abbd60042a6e10ec6874d3652df034d289ebb9). Distinct files and IDs still permit thematically or visually similar photographs. The split measures transfer within COCO and this specific representation.

## Construction and validation

For every new request, recompute the native-view and mirrored-view centers with the frozen image tower. Assign a radius equal to the smaller of .49 times distance to the nearest different request center and .95 times distance to the nearest original training image key. Distinct image requests therefore have disjoint open balls. Reject the panel on a contradictory visual collision; no request replacement was needed. Deduplicate the supplied text directions and calculate caption radii with the same separation multipliers relative to the other directions and training captions. Disable a direction on a training caption collision, with no replacement. All panels have 128 distinct within-panel target text rays per seed. The primary panel had 3 disabled requests per seed; the cached 512 panel had 1 per seed. The folded price gates were zero on the entire original protected image and text bank. Per-seed centers, radii and assignments are in the weight packets.

Using this procedure and all 2,048 original training images and their captions, the previous readout centers, radii and every one of the 1024 × 5125 dense bilateral similarity scores per seed were bitwise identical to the originally deployed towers. All six original strict supplied totals and alternative-caption R@5 reproduced. No images or captions from a new panel were used to adjust a threshold, amplitude, SVD, ridge regression, price coefficient or model weight. The preexisting original 1024 fit images were used for TF-IDF, 64-component SVD and the frozen vision-to-language ridge map, and their original proxy calibration selected per-family thresholds, amplitudes and either raw lexical or paired semantic evidence. Centers, radii and caption directions are newly written as the edit itself.

The base remains a two-tower retrieval system. For every candidate caption j with score s, the second-stage gate assigns continuous updates only within the support of an enrolled image. The score cap is the Kth highest base score of that caption on the 128 original anchor images. A candidate originally below the cap may increase only to at most the previous representable float32 below the cap. Every image already at or above that value keeps its score, including ties. Retaining all anchors in the gallery gives at least K scores at or above this cap, which proves complete reverse top-K preservation including new appended images. The resulting score also depends on request/candidate content and cannot be served solely as the original dot-product. This experiment uses the original exhaustive candidate gallery; approximate indexing, anchor removal and re-enrollment policies require separate verification.

## Two independent target panels

Values are image-to-text alternative-caption R@5 averaged over the same 128 request identities and three frozen seeds. One query counts as a hit if any of its other reference captions reaches the cutoff. Each seed has 128 observations and the underlying independent sampling units in the intervals are the 128 image identities, not 384 independent images. Intervals use 10,000 paired image bootstraps, averaged across seeds within each sampled image; no multiplicity adjustment. Values are percentages.

| Method | Previous 1024 | Cached independent 512 | Primary new 1024 |
|---|---:|---:|---:|
| Original bilateral after enrollments | 1.30 | 2.08 | 1.56 |
| Equity K=1 | 10.16 | 19.53 | 11.72 |
| Square K=1 | 9.90 | 19.27 | 12.24 |
| Cubic smoothstep K=1 | 11.72 | 21.61 | 13.02 |
| Equity K=5 | 4.69 | 10.42 | 6.51 |
| Square K=5 | 4.43 | 10.16 | 5.99 |
| Cubic smoothstep K=5 | 5.21 | 11.98 | 6.25 |

A descriptive exact-token-overlap check further separated caption transfer from a memorized sentence. Of 5,120 primary captions, 56 shared their entire encoded token sequence with a training caption, including three supplied captions and six other reference captions for the 128 enrolled images. Keeping all original candidates and competition in place, but counting only alternate positive captions absent from training by full-token equality, yielded 1.30% for bilateral, 11.72% for equity K=1 and 6.25% for equity K=5. All 4,864 standardized visual descriptor arrays were also byte-distinct. This check does not exclude paraphrases or visually similar subjects.

The primary panel had 896 unenrolled images and 4,480 captions owned by these images. The unilateral comparison to the original *unedited* towers matters: initial bilateral enrollment changed the image-to-text top choice for 8 of 2,688 unenrolled image–seed evaluations. The semantic step added zero such top-choice changes in these measurements. Initially and finally 375/384 supplied pairs were strict matches; the following 128 alternate-caption denominators include the disabled requests. On all 5,120 captions × 3 seeds, K=5 produced zero changes to the actual reverse top-five scores or complete boundary tie group, and K=1 produced zero changes to reverse top-one scores or tie group. Under equity K=1 the reverse top-five scores/tie group did change in 3,148/15,360 caption–seed evaluations. In contrast, the independent 512 gallery is smaller with twice the enrollment fraction; both support lookup and random retrieval are easier, so avoid interpreting its higher absolute R@5 as dataset improvement. Equity K=1 and K=5 paired gains vs its local bilateral are +17.45 points [13.02,22.14] and +8.33 points [5.21,11.72].

On the primary panel equity K=1 R@1/R@5/R@10 are 5.21%/11.72%/14.58%, compared with 0%/1.56%/1.82% for bilateral. The high rate of remaining misses is material. Switching to cubic under each family's own calibrated parameters at K=1 gives +1.30 points over equity, interval [−0.26,+2.86]. At K=5 cubic − equity is −0.26 [−1.56,+1.04]. The full results contain both evidence choices separately, all per-seed/per-image measurements, and unknown-direction forward/old reverse metrics. For example, K=1 equity with fixed lexical-only vs fixed paired-only evidence at the original selected thresholds is 9.90% vs 10.68%; the originally calibration-selected per-seed choice gives 11.72%.

## Exactly matched gate shape and amplitude

Before reading primary scores we bound an additional fixed control in CONTROL_PROTOCOL.md (SHA e5968ab5b6a2c0f968d84297a26181ee3e366124ca65c590f2261e2b6b3532fb). The earlier cached 512 results had already been seen. The following table uses only the primary 1024. For every shape, each seed uses the exact *equity* evidence mix and threshold, and either half or all the originally chosen equity amplitude. The setting changes only the gate shape and amplitude multiplier. These are different comparisons from the table above.

| Gate | K=1 half gain | K=1 full gain | K=5 half gain | K=5 full gain |
|---|---:|---:|---:|---:|
| Equity | 8.33 | 11.72 | 4.95 | 6.51 |
| Square | 7.55 | 9.90 | 3.65 | 5.47 |
| Cubic smoothstep | 9.90 | 11.72 | 5.21 | 5.99 |

Every protected reverse tie group and incumbent score remained unchanged. At full K=1, cubic and equity tie in aggregate, although they need not succeed on the same images (cubic minus equity paired interval [−1.30,+1.56] pp). At half K=5 the square was 1.30 points below equity [−2.60,−0.26]; cubic was 0.26 points above [0,0.78]. This narrows the previous reuse-of-images concern and independently supports local caption transfer over a larger true holdout. A finance-specific inductive advantage, general reasoning, a distribution shift, unseen-category generalization, faster end-to-end training and general replacement of BP remain untested here.

## Reproduction

The normal evaluator needs the repository's `compact` directory with its original weights and `compact/semantic` source and frozen state. The supplied data packets are small COCO-derived 16×12 RGB descriptors and token IDs. The original JPEGs are not distributed here. Execute:

```sh
PYTHON=/path/to/python-with-torch bash replay.sh /path/to/compact /path/to/compact/semantic
python verify.py --official-captions /path/to/captions_val2017.json
```

The first invocation regenerates both enrollment, alternative-caption statistics, fully matched controls and top-rank score packages in place. The second additionally cross-checks official annotation identities. Raw-source reconstruction is available with `prepare.py <original-coco_pairs-root>` when official captions, original preparation source, and the 2,048 training per-image raw patch descriptors are present. This check verifies the train-only tokenizer and train-only normalization produce the original frozen training tensors bit for bit before saving the independent inputs. `cached.py` restores the two older packets from their archived original roots. The normal `replay.sh` is independent of any earlier scratch paths, downloaded source photos, or unpublished research folders. Python dependencies are NumPy, PyTorch, SciPy, scikit-learn and threadpoolctl. Inputs, label packets, receipts, ledgers, weights and bitwise-rank packets are listed in MANIFEST.sha256. The per-seed all-arm scoring time on a single CPU thread was approximately 11–12 seconds on the primary 1024 photos and 7–8 seconds on 512; this includes integrity and rank checks and is not a backbone training or deployment-latency benchmark. Existing cloud jobs remained independent.
