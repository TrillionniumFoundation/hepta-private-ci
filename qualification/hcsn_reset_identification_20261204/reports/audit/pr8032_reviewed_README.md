# Qwen configuration-control reanalysis and latest author-program audit

## Executed result

All **10,000 released model answers** from the author of [arXiv 2612.05890v1](https://arxiv.org/html/2612.05890v1) were regraded with the unchanged original extraction and Math-Verify code. An independently written statistical implementation reproduced **66 of 66 prespecified scalar comparisons within 1e-10**. A second standard-library implementation passed **61,345 ledger checks**, including exact problem-level moments and the identity and non-timing outcomes of all 617 answers repeated after a preserved resource-limit failure.

This is a retrospective regrading and statistical reproduction of existing public answers. It performs **zero new model generations, zero training steps, zero autonomous edit searches and zero GPU inference**. The mathematical grader is reused, not independently proved. Published headline results were already known.

The main scientific result is that inference configuration explains a large part of the reported gain in this particular released edit. It does not erase the remaining cross-configuration difference, demonstrate that the edit has zero effect, or measure the chance that a new agent run will discover another successful edit.

## Results recomputed from every original record

Each condition contains the same 500 MATH-500 problems with four samples per problem. The pairing and inferential unit is the problem, not 2,000 independent answers.

| Fixed condition | Correct / 2,000 | Accuracy | Finished / 2,000 | Correct among finished | Correct among cut outputs | Mean output tokens |
|---|---:|---:|---:|---:|---:|---:|
| Original, thinking | 155 | 7.75% | 142 | 142 | 13 | 30,908.841 |
| Edited, thinking | 1,025 | 51.25% | 1,387 | 1,022 | 3 | 21,671.5965 |
| Original, non-thinking | 868 | 43.40% | 1,373 | 866 | 2 | 3,702.7535 |
| Edited, non-thinking | 900 | 45.00% | 1,379 | 894 | 6 | 3,736.7055 |
| Original, thinking, temperature 1.0; exploratory | 379 | 18.95% | 385 | 371 | 8 | 29,523.6035 |

The registered primary difference, edited thinking minus original non-thinking, is **7.85 percentage points**, with 90% paired t interval **[5.7868881, 9.9131119] points** and descriptive 95% paired problem-bootstrap interval **[5.45, 10.35] points**. The one-sided test against a five-point advantage gives p = 0.0116211796.

The secondary difference within non-thinking is **1.6 points**, with 90% paired t interval **[-0.2661804, 3.4661804] points**, and descriptive 95% bootstrap interval **[-0.6, 3.8] points**. TOST p = **0.0014067358** supports equivalence within the preregistered ±5-point margin. At ±2.5 points, the prespecified classification is inconclusive. Equivalence at a chosen margin is not a proof of zero effect.

The recovered share is exactly

```text
(0.434 - 0.0775) / (0.5125 - 0.0775) = 713/870 = 81.9540229885%.
```

Its paired-bootstrap 95% interval is **[76.8292683%, 87.1084490%]**. The edit-by-configuration interaction is **41.9 points**, with 95% paired t interval **[37.8748576, 45.9251424] points**. Thus the measured edit effect depends strongly on the inference configuration in this benchmark.

The edited-thinking/original-non-thinking output-token ratio is exactly **43,343,193 / 7,405,507 = 5.8528326285**. This is not a measured latency, GPU-hour, energy or monetary-cost ratio.

## What this comparison identifies

The thinking setting uses temperature 0.6, top-p 0.95, top-k 20, presence penalty 1.5 and a 32,768-token cap. Non-thinking uses temperature 0.7, top-p 0.8, the same top-k and presence penalty, and an 8,192-token cap. The cross-configuration primary changes multiple fields together; its remaining 7.85-point difference cannot be attributed entirely to weights. The fixed-mode comparisons estimate the edit effect under their respective inference settings.

This is one released Qwen3.5-0.8B edit and one mathematics benchmark. The author used a fixed released edited model rather than running a new autonomous discovery search. Neither this reanalysis nor the author experiment establishes a general success rate for weight-space programming. Completion-conditioned scores compare different selected subsets and should not be read as matched-subset causal effects.

We did not rerun the author's retrospective shorter-prefix grading or tokenizer-based loop detection. We did not create an alternative grader, replace absent answers with another matching rule, or change labels to reproduce the paper.

## Actual execution and parsing diagnostics

The complete successor run took **8.316029432 wall seconds and 8.022486025 CPU seconds** on one ROG CPU, with peak RSS 188,708 KiB. The independent ledger audit took **0.057038089 wall seconds and 0.051447552 CPU seconds**. These are analysis costs, not the cost of generating the source outputs or discovering the edit.

There were **zero escaped grader exceptions**, **zero observed parser log events**, and **zero observed timeout-text log events**. Among extracted answers, recorded empty gold/prediction parses were zero. Missing extracted answers were retained as incorrect under the unchanged original grader: 1,841 / 738 / 614 / 600 / 1,612 in the table's condition order. Silent behavior inside the reused grader is not independently ruled out by the absence of log events.

Every source/data/manifest identity listed in the execution plan matched on final readback. The 1,773 installed package files were individually hashed at startup; their manifest, rather than every installed package file, was rechecked at the end. Every compressed member and all five full uncompressed JSONL streams matched the author manifest; every problem ID/reference answer and sample index 0..3 passed the unchanged semantic gates. The retained scope after producing the evidence ZIP occupied **100,199,405 bytes**, below its unchanged 128 MiB cap. Full generated texts remain compressed in the original author ZIP on the authorized research host; they are not expanded into this PR.

## Preserved failures and the exact successor

| Stage | Actual outcome | Preserved consequence |
|---|---|---|
| Public capture v1 | Redirect download HTTP 503; no files downloaded | Kept the failed capture result |
| Public capture v2 | Manifest obtained; source ZIP timed out | Kept the partial capture and failure |
| Public capture v3 | All remaining public files passed published hashes | No credentialed/private endpoint was used |
| Source inspection v1 | Syntax error before execution | No grading or source mutation occurred |
| Analysis v1 | Graded 617 answers, then hit its 2 MiB per-record cap | Retained original source, plan, partial grades and failed result |
| Zero-grading size diagnosis | All five streams had 2,000 complete lines and correct hashes; 91 legitimate lines exceeded 2 MiB | Largest line was 3,799,692 bytes |
| Successor staging attempt | Addendum trailing-newline SHA mismatch before output-directory creation | Retained the failed staging tool receipt; corrected only transport text bytes |
| Analysis v2 | Only the two record-cap expressions changed from 2 MiB to 4 MiB | Regraded all 10,000 answers under unchanged scoring/statistics and resource caps |
| Independent ledger audit | All 617 repeated raw-line identities and all non-timing compact fields matched | Total v1+v2 research-answer grading calls = 10,617, still only 10,000 observations |

The first analysis consumed **1.67666022 CPU seconds / 1.725936831 wall seconds**. That work is included, not presented as an unexecuted plan. The successor does not discard overlong answers. It retains the original 1.5 GiB total streaming limit, 768 MiB process memory, 350/360-second soft/hard CPU limits, 390/420-second internal/outer wall limits, 128 MiB retained disk limit, original token caps and all JSON-schema checks.

## Evidence identities

| Artifact | SHA-256 |
|---|---|
| Author output ZIP, 62,150,462 bytes | `14a7ddc7882661c53824f06fcf796434e1e7fbb9ebc222050f079e87a9d748d1` |
| Author preregistration source ZIP, 460,146 bytes | `7c8b8e0e6cb6959b06bfa14bdd49ccb58697ad31937c2a7b69a83f8eaaace085` |
| Unchanged original mathqa.py grader | `f0d576a1adc625dede7bff749b3bf8c9a5a8f6bae43d51e2d0ee36d694e89843` |
| Analysis v1 failed result | `21a6a288cfeeca12904cf6ab832e337bbb6ed04bb2da859484d97a4af4ee7dae` |
| Analysis v2 frozen plan | `77dcb58468b80eb3b17421d843c4bc887f5481670a3f0b038d61463b69ab7d8b` |
| Analysis v2 full result | `84a60b3f1bff94f7d87adf507383e2e80b4a45bea9fb3ec3c38ee7e1a071f29a` |
| Analysis v2 10,000 compact records | `653e29d7f55453c38d38988585999d65553b9292750029a945c50752795ca803` |
| Independent compact-ledger audit result | `2861a2aaa6171f34595aaee9f3e2453ba8767ab5f4561a3bd4eb29120a8266cb` |
| Historical thin evidence ZIP, exactly reconstructable, 996,746 bytes | `013956ef6e03fad3e60c6fb6f2999c9c9cc99f36f14d05daf7ce5254af16d793` |

The original evidence ZIP contained 45 source/plan/result/dependency-manifest/provenance members plus its own complete manifest. The initial PR failed the unchanged 512,000-byte blob-size policy. A storage-only successor now retains those exact bytes as individual evidence files and five complete 2,000-record condition ledgers, with lossless reconstruction; see `STORAGE_SUCCESSOR.md` and the preserved CI failure. It includes both compact ledgers, all per-problem correct counts, original grader code with its upstream MIT notice, and author analysis scripts used for inspection only. The 62 MiB source-output ZIP and installed Python package files are intentionally not duplicated. Their exact published URLs, hashes, versions and package manifests are recorded for replay.

The final analysis H job is `1a243e8c91b-e37d-cbf9`; the independent audit job is `1a243ebbfb1-e37d-cc12`. Both actually terminated with exit code 0 and durable complete output. Full tool receipts preserve the earlier failures as well.

## Replaying without changing frozen evidence

First run `python verify_bundle.py` in this directory. It checks the outer publication manifest, all storage files, every reconstructed original scientific member and readable copies, using only the standard library. It separately reports byte-exact reconstruction of the historical ZIP. `python reconstruct_evidence.py --output /new/empty/path` materializes all original evidence files. The storage repair runs zero new grading calls and leaves all frozen scientific plans and results unchanged.

For a new full regrading, obtain the two exact public ZIPs from the URLs in the evidence manifest. Install the recorded versions in an isolated environment: Math-Verify 0.9.0, latex2sympy2_extended 1.11.0, antlr4-python3-runtime 4.13.2, SymPy 1.14.0 and mpmath 1.3.0; the executed NumPy/SciPy versions were 2.3.5/1.16.3. Use the unchanged included grader. The source chooses its data root from its parent directory, while the frozen plans contain original absolute input paths. A replay on another machine therefore requires a **new execution plan with relocated paths and identical input hashes**, preserving the original plan and linking its SHA. Do not overwrite the frozen result or present a replay as a new independent model sample.

The second compact-ledger checker has an explicit original root constant; an alternate-location rerun likewise needs a labelled source/execution successor. Its already executed result is not dependent on running that checker again.

## Latest author-program audit and relevance to Hepta

`AUTHOR_METHODS.md` records actual pinned Weights2Fix programs, CoreTab/CoreWSP's information and comparator protocol, and this configuration-control result. It distinguishes validation-guided gradient-free edits from original model training, teacher labels, automatic optimization, topology changes, and source-only inspection. No Weights2Fix segmentation quality or CoreWSP author-quality result is claimed as ours.

For Hepta, this evidence supports a concrete control requirement: compare direct parameter edits with a fixed-weight inference/calibration/runtime configuration baseline under the same information and budget accounting. It does not authorize relaxing all-state retention, replacing a clipped cumulative-cost NDU objective with mean linear utility, or treating an aggregate improvement as market-profit proof. Private pocket4 parameters and feature rows are absent from this archive.
