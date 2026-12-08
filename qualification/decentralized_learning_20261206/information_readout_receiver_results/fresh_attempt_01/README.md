# Receiver-only information diagnostic: sealed fresh attempt 01

**Numerical audit completed; 12 of 96 predeclared quality groups passed, and 84 failed.** A group passes only when both A and B MSE are at most 0.05 in every one of its six fixed parent seeds. Passing the storage audit is a different claim from meeting this quality gate.

## Frozen identities and actual execution

- Source freeze: `35d9496f8ac5bf6a92db458d7eed7f0263a19159`.
- Complete fit publication, verified before fresh launch: `b977d75a3483ea57641b266db36f11fc7eb02b5c`.
- Fit closure SHA256: `8b403bf9d62bf8dc7186c587a47ee0727970c9fb0cd1b5ce52221b31ac787f1e`.
- Fresh closure SHA256: `0a80a7b9e96b66510bebb3f1e255c58a749a13ef522ea3fe02d35bafe3c3d9ba`.
- Unique fresh job: `1a24c614424-e37d-147f0`, confirmed terminal exit 0 with complete durable logs.
- Stored-array audit job: `1a24c684d21-e37d-1483f`, confirmed terminal exit 0.
- Original fresh rows: 576; all are retained. No new fitting, normalization, lambda selection, hidden parameter edit, BP, or model choice used these fresh samples.

There are 12,288 unique fresh task episodes: six fixed seeds, two distributions and 1,024 episodes per seed/distribution, balanced 512 per query. Each task set is shared by the two parent families and three delivery policies. Thus the actual instrumented model workload is 72 physical cases and 73,728 episodes, plus 72 T-replay and 72 U-replay calls, each covering another 73,728 episodes. Replayed episodes and shared inputs are not additional independent training data.

The original fresh process took **245.385833 seconds wall including child imports**, 214.218239 user CPU seconds and 1.774654 system CPU seconds. The stored-array audit took **7.624336 seconds wall**, 6.633218 user CPU seconds and 0.578019 system CPU seconds, and performed no network replay, fit or SVD. Costs include the exact commands and thread environments in the outer receipts. Concurrent independent work can affect elapsed host time; these are recorded costs, not an equal-compute optimizer benchmark. The separately published fit retained all 1,728 lambda heads and 1,152 SVDs and took 297.473945 seconds wall; its inherited parent-search costs remain in its original receipts.

## Receiver information and decoder scope

Each observation uses only data delivered to the receiver: 40 time slots, two ordered source ports, three FP32 payload values, the actual receipt mask, and the receiver's local query. The query is zero before step 30 and fixed thereafter. Marker/onset/width, source target values, labels and global source state are not decoder inputs.

- **Z:** three final receiver features.
- **H:** all 28 final receiver state coordinates.
- **U:** the 40 actual receiver scalar drives, in their original order.
- **T:** the 240 delivered payload coordinates and 80 receipt-mask bits in their original time/port order.

Both frozen decoder families were reported for each view: affine, and affine plus 64 fixed random Fourier features. The latter computes its internal projection/cosine in FP64 and casts to FP32; final design and prediction use FP32. Ridge fitting and lambda selection had already occurred in the sealed fit. This is a mixed-precision fixed-basis diagnostic, not a reproduction of a general weight-programming optimizer.

Physical trace replay uses the pinned original shapes, coordinate positions and FP32 operation order. All 72 fresh traces passed their retained T/U replay guards. The independent audit checked their linked bytes and all 504 retained guard booleans; it did not execute another network replay. Bitwise agreement applies to this pinned implementation, numerical environment and actual tested cases, not arbitrary models or platforms.

## Complete predeclared quality comparison

Each table cell is **mean combined MSE; number of seeds meeting both A and B MSE <= 0.05**. A quality group passes only at 6/6. Individual A/B metrics and the exact failing seed lists are in `SUMMARY.json` and `audit/AUDIT.json`; all 504 fixed paired contrasts are retained in the full audit.

| Parent | Distribution | Delivery | Decoder | Z | H | U | T |
|---|---|---|---|---:|---:|---:|---:|
| frozen | wide | dense | affine | 0.253938; 0/6 | 0.238896; 0/6 | 0.238773; 0/6 | 0.077496; 2/6 |
| frozen | wide | dense | affine_rff64 | 0.226993; 0/6 | 0.234124; 0/6 | 0.219367; 0/6 | 0.081714; 2/6 |
| frozen | wide | periodic8 | affine | 0.297757; 0/6 | 0.286199; 0/6 | 0.297308; 0/6 | 0.189276; 0/6 |
| frozen | wide | periodic8 | affine_rff64 | 0.258968; 0/6 | 0.268071; 0/6 | 0.267161; 0/6 | 0.182523; 0/6 |
| frozen | wide | rise1 | affine | 0.317619; 0/6 | 0.314567; 0/6 | 0.294858; 0/6 | 0.079795; 3/6 |
| frozen | wide | rise1 | affine_rff64 | 0.304234; 0/6 | 0.301488; 0/6 | 0.275674; 0/6 | 0.100882; 2/6 |
| frozen | late | dense | affine | 0.325119; 0/6 | 0.182134; 1/6 | 0.041861; 3/6 | 0.013829; 5/6 |
| frozen | late | dense | affine_rff64 | 0.291557; 0/6 | 0.178007; 1/6 | 0.004113; 6/6 | 0.002798; 6/6 |
| frozen | late | periodic8 | affine | 0.472369; 0/6 | 0.437906; 0/6 | 0.432334; 0/6 | 0.416060; 0/6 |
| frozen | late | periodic8 | affine_rff64 | 0.466245; 0/6 | 0.436573; 0/6 | 0.424361; 0/6 | 0.398188; 0/6 |
| frozen | late | rise1 | affine | 0.437450; 0/6 | 0.279115; 0/6 | 0.021770; 5/6 | 0.003782; 6/6 |
| frozen | late | rise1 | affine_rff64 | 0.378903; 0/6 | 0.271857; 0/6 | 0.002192; 6/6 | 0.000616; 6/6 |
| program16_11 | wide | dense | affine | 0.209151; 0/6 | 0.183533; 0/6 | 0.175645; 0/6 | 0.034904; 5/6 |
| program16_11 | wide | dense | affine_rff64 | 0.178230; 0/6 | 0.175161; 0/6 | 0.156011; 0/6 | 0.042959; 4/6 |
| program16_11 | wide | periodic8 | affine | 0.274318; 0/6 | 0.268309; 0/6 | 0.269536; 0/6 | 0.102686; 0/6 |
| program16_11 | wide | periodic8 | affine_rff64 | 0.232265; 0/6 | 0.250180; 0/6 | 0.237892; 0/6 | 0.102057; 0/6 |
| program16_11 | wide | rise1 | affine | 0.295463; 0/6 | 0.289755; 0/6 | 0.257261; 0/6 | 0.031913; 5/6 |
| program16_11 | wide | rise1 | affine_rff64 | 0.258176; 0/6 | 0.259348; 0/6 | 0.227497; 0/6 | 0.040664; 5/6 |
| program16_11 | late | dense | affine | 0.176671; 0/6 | 0.041213; 4/6 | 0.020447; 5/6 | 0.008483; 6/6 |
| program16_11 | late | dense | affine_rff64 | 0.135039; 0/6 | 0.037684; 4/6 | 0.003886; 6/6 | 0.002789; 6/6 |
| program16_11 | late | periodic8 | affine | 0.410678; 0/6 | 0.407767; 0/6 | 0.406584; 0/6 | 0.401855; 0/6 |
| program16_11 | late | periodic8 | affine_rff64 | 0.406854; 0/6 | 0.407426; 0/6 | 0.399029; 0/6 | 0.391657; 0/6 |
| program16_11 | late | rise1 | affine | 0.140354; 0/6 | 0.056130; 2/6 | 0.013203; 6/6 | 0.000775; 6/6 |
| program16_11 | late | rise1 | affine_rff64 | 0.118268; 1/6 | 0.053526; 3/6 | 0.001663; 6/6 | 0.000781; 6/6 |

All 48 wide-distribution groups failed. All 32 periodic8 groups failed. All 48 final-state Z/H groups failed. The 12 passing groups are confined to late-distribution T (seven groups) and U (five groups). These overlapping counts must not be added together.

For the fixed program16_11 parent and late/rise1 task, mean affine MSE is Z 0.140354, H 0.056130, U 0.013203 and T 0.000775. Its T Fourier result is 0.000781, so adding the frozen Fourier basis does not uniformly improve performance. The corresponding dense T results are 0.008483 affine and 0.002789 Fourier. The periodic8 T affine result is 0.401855, with A MSE 0.765550, close to the same fresh sample's A zero-reference MSE 0.760014.

A positive T/U result demonstrates that a declared receiver-side function can recover useful information in these specific cases. Failures of the fitted Z/H classes do not prove that the receiver state has no information: the state can encode a nonlinear function that these finite decoder classes or this finite fit do not recover. Similarly, a failed T decoder is not an information-theoretic impossibility proof. The separate causal cutoff proof, with its stated assumptions, is the basis for a missing-message lower bound.

For wide/program16_11/rise1, T affine mean MSE is 0.031913, but seed 65201 fails the per-query threshold. That group remains a failure; favorable average error does not override retention or worst-seed gates.

## Communication accounting

Dense transmits 80 three-coordinate payloads, 960 payload bytes per episode. Periodic8 transmits 10, 120 payload bytes. Rise1 transmits exactly 12 on the late distribution (144 payload bytes) and a mean of 11.7903645833 on wide (141.484375 payload bytes), at most 12.

These are payload counts only. T explicitly includes receipt timing and ordered ports; wire headers, timestamps, protocol framing, synchronization and transport overhead are excluded. This is not a claim of a complete 144-byte network protocol, nor a proof of arbitrary asynchronous latency tolerance.

## Audit, raw evidence and publication packaging

The stored audit recomputed 576 predictions bit-for-bit, 576 metric records, 576 zero references and 576 frozen-selection links. It checked the exact fit/fresh closures and source identities before and after. All 96 quality groups and all 504 fixed comparisons remain, including negative results.

The 809 original fresh files contain 27,443,125 bytes. Thirteen lossless tar.xz files contain each original exactly once, plus audit sources, full audit, outer receipts and logs. The package script verified every archived member by decompression, length and SHA256 and checked the original closure again. Total archive size is 22,986,892 bytes. `ARCHIVES.json` gives member placement and exact identities; `RAW_MEMBERS.json` indexes every original fresh file. The shared archive contains the original `EVALUATION.json`, not just selected summary rows.

This packaging does not rewrite original numerical files. Native transport failures are retained separately; re-reading an immutable chunk is not a rerun of the fresh experiment. Git object storage and branch publication are separate steps: the publication manifest records exact object receipts, and the parent coordinator verifies the final branch tree.

The evidence establishes a bounded synthetic receiver diagnostic. It does not establish foundation-model emergence, superiority to existing agents, a real-user training grant, independent utility, production adoption, or a proof-of-useful-work reward.
