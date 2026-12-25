# Primary-source verification for weight-space programming

Cutoff: 2026-12-06 America/New_York. These November/December papers were checked
against their arXiv HTML and PDF, and against the author-linked repositories
where available. They are preprints; the Sparks item is an author research blog.
Their existence and released code are distinct from independent confirmation of
every empirical claim.

| Source | Official record and available artifact | Verification scope |
|---|---|---|
| Sparks of Weight-Space Programming | https://rikiyat.github.io/blog/weight-space-programming/ ; https://github.com/RikiyaT/lm_understand-logs | Author blog and logs, repository commit `4d09ba6d6a7e891dd8063974dfe81b3d78e3494f`. This is not a peer-reviewed journal article. |
| Exploring Weight-Space Programming | https://arxiv.org/html/2611.09382v1 ; https://arxiv.org/pdf/2611.09382 ; https://github.com/WSP-Scope/WSP-Scope-Project | HTML/PDF/title agree. At commit `d51670cab60364eafd44000a0e9a65a75cc9ac56`, the repository contains the paper PDF, not an executable implementation. Do not claim local reproduction. |
| WeightCode | https://arxiv.org/html/2611.25476v1 ; https://arxiv.org/pdf/2611.25476 ; https://github.com/Gen-Verse/WeightCode | HTML, PDF and repository identify the same paper. Commit `297c24db4b63c09a78d3552ac5f90865eaf95c9a` includes runnable NumPy SCAN replay, pinned model/program/test hashes and tests. The sibling `weightcode_replication/` directory records our independent replay. |
| Edits Without Abilities | https://arxiv.org/html/2611.39858v1 ; https://arxiv.org/pdf/2611.39858 ; https://github.com/misraj-ai/wsp-vlm | Author repository exists with implementation, commit `8490d5bd3fa3f40d7f9548bc4e42e4675191db31`. This audit did not download its VLM checkpoint or rerun its twelve editing searches. |
| CoreTab / CoreWSP | https://arxiv.org/abs/2612.01168 ; https://arxiv.org/html/2612.01168v1 ; https://arxiv.org/pdf/2612.01168 | arXiv lists submission 2026-12-01. The PDF has a December 2 header; the abstract names CoreTab and the body names CoreWSP. These are a naming/date presentation discrepancy within the same paper. No author code link was located in the inspected article. |

## Boundaries that must not be blurred

WeightCode appendix A.1 explicitly excludes output-objective gradient/finite
difference optimisation, solvers on label-derived targets and iterated
label-driven updates from its **main experimental protocol**. This is an
author-defined protocol, not a universal definition of weight programming.
It does not prohibit all use of labels: the agent receives labelled examples,
can use them for permitted checks, and SCAN's supplied grammar permits deriving
answers. The released SCAN program reads 64 old labelled commands, constructs
centroids from existing weights and sets its operative bias from the network's
label-free output margins. Our independent RLS and exact constrained least-
squares code is BP-free fitting, not a replication of that strict protocol.
The repository also contains a ridge-head example; that broader toolkit does
not alter the paper's stated main-protocol exclusion.

WeightCode reports 30–130 minutes and US$5–13 per discovery session for the
small settings, separately from a few minutes to rerun a kept program. Our
local replay excludes that original discovery cost and original model training.
CoreTab reports 80.5 hours, 26.1 million output tokens and US$1,224 to construct
120 task-split predictors. Its 238-times headline concerns inference latency,
not construction or training speed. Neither source establishes a universal
replacement for learned multimodal representations.

## Reopened primary sources for the parent report

The following retrieval references were reopened in this task; the parent must
open the URLs itself before citing a child retrieval reference in a final answer.

- WeightCode HTML: `turn446467102view0`; repository: `turn446467102view1`.
- WeightCode exact protocol and SCAN comparison: `turn942444099view0`.
- WeightCode discovery costs and cross-model reuse: `turn942444099view1`.
- CoreTab HTML: `turn446467102view2`; construction costs: `turn942444099view2`.
- Edits Without Abilities HTML: `turn446467102view3`.

## Relation to older editing methods

EMMET (Findings of EMNLP 2024) is verified at
https://aclanthology.org/2024.findings-emnlp.903/ . Its equality-constrained
linear-map update is a useful subproblem, not evidence for direct synthesis of
an entire multimodal network. AlphaEdit (ICLR 2025) is verified at
https://arxiv.org/html/2410.02355v1 and the official proceedings. Its empirical
eigenspace cutoff is approximate; constructing target hidden states still uses
optimisation. MEND, https://arxiv.org/abs/2110.11309 , explicitly transforms
gradients with a learned editor. None should be advertised as a strictly
gradient-free, general substitute for all training.
