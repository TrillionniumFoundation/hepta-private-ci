# OpenWSP public score arithmetic audit

This directory independently reaggregates the public OpenWSP `paper_v8.json` export at commit `e2e6ba0828730b006d80764fe922c226f7729013`. It contains executable standard-library Python, the complete arithmetic result, the actual bounded-run receipt, and input provenance. The audit completed once on 2026-12-01 UTC (2026-11-30 in America/New_York).

**Result: PASS for exported arithmetic.** All 14 complete settings reproduce the published overall index. The largest difference between the exact-mean calculation and the published parsed binary64 overall/family values is zero. A separate V8 ordinary-summation calculation of the 14 complete overall means agrees within (1.4210854715202004e-14).

This is an audit of already exported scores. It did not run a new agent, inspect an edited checkpoint, independently rescore raw responses, or reproduce a weight-edit experiment.

## Frozen input and implementation

| Object | Identity |
| --- | --- |
| Upstream repository | [MoreiraP12/OpenWSP](https://github.com/MoreiraP12/OpenWSP) |
| Commit | `e2e6ba0828730b006d80764fe922c226f7729013` |
| Export path | `results/paper_v8.json` |
| Export Git blob | `0c8fbe1249463e31297579fb94992d70943fa2fa` |
| Export bytes | 203635 |
| Export SHA256 | `6940a112505158d5b9b9199467a6cf9eedd59e7d92fcddddbc34b2516b4e0b4c` |
| Auditor SHA256 | `eaeca29acfbbbbe7c025f16e26f49a0addd2ca638b2d438a0374c6be29d0bc7a` |
| Actual RESULT.json SHA256 | `e8a1558e08a85dd90d923b1f5bcf301b59fd8d8fd6b7be028e5e502a3e52f40f` |
| Actual OWNER.json SHA256 | `38cf66b7547012c64a1e75a2c8571830ad41db88ae613da4196af885f601bd14` |

The author export's embedded build time is `2026-11-25 08:34 UTC`. The pinned repository commit and the later audit date are separate identities. The program validates the complete input SHA1 Git blob, duplicate JSON keys, finite values, task inventory, score-array shapes and coverage before aggregating. It never silently turns a missing result into a zero.

Means are computed as exact rational sums of the binary64 values produced by Python's JSON parser, then rounded once for display. This is not exact decimal arithmetic on the original token spelling. Each mean also retains its rational numerator and denominator.

## Coverage and complete-setting comparison

The export declares 152 tasks. Seven practice tasks are excluded, leaving 145 scored tasks and 168 scored cells: 43 read, 31 edit and 94 skill cells. The export contains 15 settings; 14 cover all 168 cells. The paper's main comparison uses 11 settings, including the explicit high-effort Claude settings. Default and high-effort settings must not be silently substituted.

The following is the paper-main subset, in its declared order. The result file additionally records all settings and family means.

| Setting | Present first-pass cells | Normalized index |
| --- | ---: | ---: |
| gpt-6.1-sol | 168 | 51.048449 |
| claude-opus-5-5-high | 168 | 37.610107 |
| claude-sonnet-5-5-high | 168 | 33.740378 |
| gpt-6.1-terra | 168 | 28.960559 |
| claude-haiku-5-5-high | 168 | 8.949192 |
| gpt-6-luna | 168 | 6.777072 |
| qwen3.8-27b | 168 | 7.513720 |
| minimax-m2.7 | 168 | 4.453117 |
| deepseek-v4-flash | 168 | 4.361878 |
| inkling-2-mini | 168 | 4.138854 |
| qwen3.8-27b-nothink | 168 | 4.104617 |

These are normalized task indices, not a percentage of tasks solved or a common raw accuracy. The auditor uses the first score slot only and retains numerical zeros. Second-pass values remain excluded even where present. The incomplete Fable setting has 29 first-pass cells with a present-cell mean of 17.903435701179784. Its full-168-cell comparison is deliberately null.

## Matched edit cells

For GPT-6.1 Sol, the 14 matched edit cells have an exported weights-only mean of 55.03500196347994 and a full-access mean of 77.93610844309855. Eleven cell differences are positive, two negative and one zero. The complete result preserves every pair for each complete setting.

This establishes the arithmetic of a protocol comparison in the authors' results. It does not establish a paired-seed causal effect, a new successful edit, or preservation of unrelated capabilities. In particular, an improved mean does not imply every cell improved.

## Four skill variants

The four common GPT-6.1 Sol skills expose important variation.

| Skill | Hand | One step | Open | Search |
| --- | ---: | ---: | ---: | ---: |
| sql | 49.494949 | 86.868687 | 94.949495 | 83.838384 |
| tool | 7.142857 | 64.285714 | 97.619048 | 80.952381 |
| if_q3 | 12.707182 | 13.812155 | 18.232044 | 41.436464 |
| ttt | 79.310345 | 12.068966 | 82.758621 | 82.758621 |
| Mean over these four | 37.163833 | 44.258880 | 73.389802 | 72.246462 |

The information, interaction budget and feedback differ across these variants. Four skills from one recorded run per setting do not support a universal ordering of optimization methods or a matched-compute training comparison. The auditor does not manufacture confidence intervals or additional agent seeds.

## Run and resource scope

The retained owner receipt reports one execution, 2,381 first-pass score values audited, 0.032412 total process CPU seconds and 0.026398121990496293 seconds from owner entry to the decision. The frozen allowance was 5 CPU seconds, 10 wall seconds, one CPU and 512 MiB address space. The wrapper used pinned source and input bytes and verified them afterward.

No child processes, provider calls, neural forward passes, training, resampling or parameter edits occurred. Final owner-receipt serialization/fsync is excluded from the reported decision timing. These timings describe our small arithmetic audit, not the authors' experiments, model serving, original training, or total weight-edit discovery cost. The private execution wrapper is not copied into this public research directory; its source/protocol hashes and the complete actual result/owner receipt are retained in provenance.

## Recompute

Use Python 3 with its standard library. Obtain the exact public input from the pinned commit, then run:

```sh
curl --fail --location \
  https://raw.githubusercontent.com/MoreiraP12/OpenWSP/e2e6ba0828730b006d80764fe922c226f7729013/results/paper_v8.json \
  --output paper_v8.json
python3 audit_published_results.py paper_v8.json replay.json
```

The script rejects an input with the wrong Git blob or malformed coverage. The output path must be new; an existing file is not overwritten. The command-line wrapper adds local timing fields to the deterministic arithmetic result, so compare the arithmetic fields rather than expecting the replay file hash to equal the retained result file.

## What remains unresolved

The upstream public README at the pinned revision says the fine-tuned task weights and full harness are forthcoming. Public exported scores cannot replace those artifacts. This audit therefore does not close full OpenWSP reproduction, raw-answer rescoring, independent agent variance, hidden-test validation, or direct-edit versus traditional-training quality/cost comparison.

For a native Hepta weight-edit system, the useful methodological consequence is to keep the artifact identity, observed information, candidate construction, exact parameter delta, verification and rejection/rollback receipts separate. A successful arithmetic check is evidence for its stated arithmetic scope only.

## Primary references

- [OpenWSP paper, arXiv:2611.36676v1](https://arxiv.org/abs/2611.36676v1).
- [Pinned OpenWSP source tree](https://github.com/MoreiraP12/OpenWSP/tree/e2e6ba0828730b006d80764fe922c226f7729013).
- [Pinned score export](https://github.com/MoreiraP12/OpenWSP/blob/e2e6ba0828730b006d80764fe922c226f7729013/results/paper_v8.json).
- [Project page](https://moreirap12.github.io/OpenWSP/).
