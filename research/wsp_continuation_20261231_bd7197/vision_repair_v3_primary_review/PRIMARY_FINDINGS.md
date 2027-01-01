# Official v3: bounded primary-source findings

Source: [arXiv 2611.28781v3](https://arxiv.org/html/2611.28781v3), revised 24 December 2026. These are author-reported observations, not independent replications.

| ID | Finding | Section |
|---|---|---|
| F01 | The final language uses at most 16 operations and 2,048 index integers; weights derive from stored tensors and discrete choices. | H.1–H.3 |
| F02 | Operations include rearrangements, swaps, signs, listed scales/powers, stored-vector offsets, quantization wraps, and for_pairs; pairing follows storage order. | H.1–H.3 |
| F03 | The main 45-case experiment used earlier languages. The final builder reproduced 159/160 repairing programs, nine rewritten by authors. | H.2–H.3 |
| F04 | Zero-tool diagnostics compare normalization statistics/kernel sums or auxiliary-head structure; some allowed calculations used image moments. | G.5; O |
| F05 | Repair uses (s_edit−s_def)/(s_ref−s_def)≥0.8, not byte equality. Repair/adaptation depends on the declared reference task. | 2; H.4–H.7 |
| F06 | The budget is 50 forward-tool calls; language medians are four/three. Recorded agent median wall times are 10.7/3.7 minutes; input/output tokens and cache fractions are separately reported. | C; H.2; K |
| F07 | Probe and scorer use different precision. Audits disclose exceptions, including computation outside the tool. | H.9; O |
| F08 | Operation design and revisions used earlier outcomes. Builder reproducibility, approximate weight restoration and measured task recovery are different claims. | H.1–H.3; G.9; H.7 |
| F09 | Records cover 380/361 sessions: median input tokens 2.9m/0.7m, outputs 33k/5k; 96–97% of inputs were cached. Up to six runs shared a machine. | K |

The numerical summaries above do not establish completeness of unavailable raw artifacts. Source and custody status are in ARTIFACT_CLOSURE.json. The rest of this package develops our own implications, interfaces and proposed checks.
