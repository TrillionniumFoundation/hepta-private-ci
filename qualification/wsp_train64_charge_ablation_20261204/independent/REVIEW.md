# Independent verification of the three retained charge-path ablations

The independent checker passed **5,068,137 checks** in **19.742695525 seconds**, using 19.644539542 CPU seconds and peak RSS 101,024 KiB. Actual job `1a24381fcd8-e37d-c380` is succeeded/exit0 with complete durable output. It ran from 2026-12-05 00:02:02.938531 UTC to 00:02:22.680837 UTC. The frozen audit plan is `30e918227d02a55cb00e8a4a10cc676672c82197900a91106ffce55bbdcd910b`; result is 165,869 bytes, SHA-256 `ab3cdf70fc25dd41fc39637d2075829c5ad972a3546e944157a38f6e5a8acd3a`.

This is a post-result, read-only audit. It performed **zero model/native calls, optimizer calls or new draws**. It does not count the original 96 native calls as new experiments. It imports its own separately qualified exact graph algebra, with no producer-code or NumPy/SciPy import. All 456 pinned files remained unchanged.

## Verified results

Each variant was evaluated on all 64 original TRAIN worlds and all 29,215 enumerated states. The actual original reference is the true-trained checkpoint `608e4f54...`, not derived `d64fe724...`. The independent exact-Fraction mean intervals are:

| Frozen edit | Changed neural words | Mean root gain interval | Negative states | Unresolved states | Remaining action / terminal alias groups |
|---|---:|---|---:|---:|---:|
| zero_charge | 48 | [-0.0077731951712942705, -0.007773195170925207] | 1,360 | 46 | 0 / 0 |
| mean_anchor_zero | 96 | [-0.010339977562941804, -0.010339977561583948] | 249 | 23 | 0 / 0 |
| mean_anchor_half | 96 | [-0.006999989150405892, -0.006999989149456725] | 125 | 17 | 15 / 7 |

The exact rational endpoints, not the displayed rounded decimals, are retained in RESULT.json. Native and independent negative/unresolved counts agree for all three variants. All three means are strictly negative and every variant fails all-state retention. These are finite TRAIN-cohort conclusions, not population estimates or evidence from a new holdout.

The original policy had 28 action-inconsistent and 11 terminal-winner-inconsistent groups among 3,186 groups that agree on complete State except accumulated charges. The two complete removals of the charges input produce identical score words within every such group. The half edit leaves 2,782 groups with nonidentical score words, including 15 action and 7 terminal-winner inconsistencies. Eliminating an alias does not by itself certify useful control behavior: the complete removals also reduce return.

## What was reconstructed independently

The checker recomputed the exact equal-State charge mean over the original 29,215 emitted public features and its correctly rounded F64 anchor. It reconstructed the three frozen multiplication/addition sequences from the trained w1 column and b1 words, checked every actual changed index, exact L1/Linf norm, admitted finite parameter shape, protected neural word and non-network field. Bias recentering was checked as the actual two-step F64 operation, not an idealized single real addition or fused multiply-add.

All 96 retained request/response/stderr sets were bound to their source, candidate, public JSON, environment, ordered two-world pair and complete state count. The original and candidate policies share the identical retained reference graph, endpoint/probability enclosures and represented fee words. Every baseline score/State/legal mask/edge was compared with the separately qualified no-op feature extraction. Candidate choices were reconstructed from the **actual native score words** and lowest-index tie rule.

For every state, the checker then rebuilt both policies' values and coupled deltas through exact Fraction simplex-box expectations. Each native root interval enclosed the independently reconstructed interval; all aggregate native intervals were also reconstructed exactly from the retained per-world outputs. Every charges-only group and detailed action/terminal discrepancy was regenerated. This does not independently rerun the entire encoder: it relies on the pinned actual native candidate scores while independently validating their argmax and policy-value consequences.

The audit's containment requirement is intentionally sufficient rather than generally necessary. Its coupled DP uses identical-action cancellation and does not implement all of the native reader's terminal/general-advantage tightening. Two independently valid bands could therefore fail this containment check in another dataset without implying a native arithmetic error. Here the original unrelaxed check passed for every world; no tolerance or retrospective relaxation was introduced.

## Preserved execution and transport history

The original 96-call experiment has freeze 35,580 bytes/SHA `cd6cf99b8f56f11fe5416a47c391357e27a243c481ba106d438de47512fe2161` and result 1,405,805 bytes/SHA `c42abc6458900aa773cfaa43ba687c06963dc38018f2aff3ed37a3772ef84b49`. Their original bytes are retained in original_metadata/. The parent preserved the original experiment's authoritative receipts separately.

An earlier read-only metadata-retrieval job, `1a2436cce42-e37d-c19e`, was reported launched before all ROG routes became unreachable. After recovery, the parent observed its remote job directory absent. That does not prove it never executed; its historical status remains unresolved. It was **not resubmitted**. Instead, the already known experiment files were recovered directly with version-pinned bounded binary reads and whole-file SHA verification. METADATA_RECOVERY_RECEIPT.json retains the available start/error history and every chunk pin.

The independent audit itself had never previously been submitted. It received a new, explicit source/plan seal and was dispatched once after transport recovery. Its result was read back in three version-pinned chunks and checked as a complete file. No scientific input or result was regenerated to repair transport.

## Limits and next construction

The objective remains fixed-deadline additive terminal reward minus represented future charges under the normalized physical table plus TRAIN-fitted decoder reference. This audit neither authenticates population/market law nor removes accumulated costs from a clipped NDU objective. The negative ablations justify retaining their failure and proceeding to a separately frozen policy-improvement construction, not selecting the least-negative edit as a production change. No live source, model pointer or trading service was modified.
