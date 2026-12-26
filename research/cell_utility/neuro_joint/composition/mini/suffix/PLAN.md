# Transfer conditional state machines to an omitted domain

Use [the fifth-action cut](../horizon/PLAN.md) and the same previously
exposed three public Mini simulation archives. For each target domain,
fit only on the original fit identities in the **other two** domains.
No target data for model selection, no validation, no new identities,
no domain ID in the inference interface. Freeze all learners before
scoring the original evaluation identities in the omitted domain.
Splits may overlap across rotations, so do not count three independent
experiments. Use the same pooled fit across all three domains only as a
separate sensitivity, never for the omitted-domain choices.

## Reusable state

Take the observed five rich structural symbols of [horizon](../horizon/cuts.py).
Generate one demonstration of the next three action categories, stopping
at first END. During training, after each demonstrated action, append
only its category with a distinct generated-token tag, retaining at most
five symbols. During prediction, append only the **candidate** category
on each branch. No tool-result feature, true next action or future
observed role is available during prediction. Evaluate all 585 valid
paths with absorbing END.

Build a reverse suffix tree of observed contexts for next-category
prediction. At every suffix estimate the nine-category categorical
law with Dirichlet(1/2,...,1/2). Decide between one shared state and
splitting by the preceding symbol by maximum subtree log evidence,
subtracting one binary decision cost at each visited depth below five,
ties merging. Score only the observed support and explicitly describe
the convention for unobserved children. Use the deepest surviving
suffix if a child is missing at prediction. Implement a deterministic
online state update by retaining all prefixes of the chosen suffixes,
and verify equivalence to a direct history lookup. No thresholds,
tree depth or concentrations selected on any evaluation domain.

## Comparisons and criteria

* Unpruned longest observed suffix, all-one-state, fixed last two
  **categories** and pooled last-category counts without observed flags,
  and identical pruning on categories without flags (keep generated
  tags in this ablation). Same transition counts and smoothing.
  Add a constant 3-step phase control, a direct path predictor on rich
  histories with the frozen alpha 16 hierarchy and the original direct
  ordered-pair control. Include a copy-last no-training baseline.
* Report native CellHeadV1 verification for all learned transition rows
  and the pooled-versus-separate head equality with matching categorical
  encoding. Charge state construction, updates, output parameters and
  search separately. No latency or independent devices claim.
* Report task-weighted hit, path Brier, prefix hits and population hit
  with unavailable starts as misses. Aggregate by omitted domain,
  over all omitted-domain predictions and separately on unseen input
  histories, unseen target triples, and unseen combinations with observed
  adjacent pairs. Define unseen-combination input as an unseen rich
  five-symbol string whose four adjacent pairs all occur among donor
  five-symbol strings. Define the analogous unseen target case using
  the two adjacent pairs of the padded three-action target. Report
  empty cohorts and include a separate category-only input diagnostic.
* Primary requires >=.01 more path hit on all omitted-domain trials
  than both the unpruned and fixed pair transitions, no worse path
  Brier than either, every domain within .02 hit of both and a
  strictly positive hit difference against both on the unseen-combination
  input cohort. Report task-paired percentile intervals (4,000 draws,
  seed 2412634), counts and failures, including if novelty is too rare.
  Interpret as exploratory simulation rather than real-world utility.
