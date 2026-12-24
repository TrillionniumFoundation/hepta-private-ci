# Three-step prediction on previously exposed simulated assistant histories

Use only the three public Mini archives and the pinned object verification,
assistant-visible projection and 92 / 93 / 93 identity split already used
in [the calendar study](../../peers/gossip/transfer/calendar/README.md).
This is a fixed offline fit / validation / evaluation exercise, with no
claim to original calendar availability or fresh held-out evidence.
No text, arguments, private device, new source, reward or execution.

## One forecast per episode

Use the first two *scorable* assistant actions as input, given as a pair
of eight-way categories. Use the existing category rule for reply (0)
or family of the first tool invocation (1..7). Predict the next three
such actions, padding with absorbing END (8) only after the episode ends.
Exclude an episode only if two actions have not yet been observed.
Report exclusions and task coverage in every split, END prevalence and
diagnostics with and without END. Never filter by future length,
success or whether the next actions are tools. Use no overlapping cuts.
A third-horizon-only learner must see neither of the two target
intermediates or their overlapping suffixes. Explicitly note that END
in the third position can partially reveal early termination.

## Frozen designs

All learned policies fit only on the 92 training identities. Use the
validation identities solely to select a diagnostic alternative among
fixed choices before evaluation labels are read by the scorer. Keep the
fixed eight-group design primary. Generate predictions for all 64 seed
pairs before evaluating any test label. Cache native Rust CellHeadV1
logits for every conditional in Q24. No teacher-forced evaluation.

* Main arm. Count transitions along the demonstrated path through
  the first END. Update the two-category state by shifting in the new
  category. Use smoothed rows (four pseudocounts from pooled empirical
  transitions with unit smoothing). Merge the 64 contexts down to eight
  groups by minimum Ward increase, using context count plus four as mass.
  Pool original counts per group then smooth once. Compare 1, 2, 4, 8,
  16, 32, 64 groups (select by validation path Brier, ties smaller K),
  fixed eight groups by last category, 32 balanced random eight-group
  partitions with seeds 2412600..2412631 and an unmerged 64-state head.
  Decode the path by enumerating all 585 valid sequences, multiplying
  conditional probabilities at predicted states. Also compare greedy
  execution. Compare the eight native width-one heads with one width-eight
  head over the identical learned group index and the same 72 action
  product terms. Verify exact scores and paths.
* Strong supervised alternatives. Direct path frequencies with the same
  four-count hierarchical smoothing in 585 classes, and three separate
  nine-category horizon predictions whose product is normalized over
  valid paths. Use both last category and full context for each.
  These approaches see exactly the same demonstration keys and lengths.
  Score the third-horizon-only baselines in isolation with the same
  input choices and no other targets. Also include no-training uniform
  valid paths and deterministic copy or alternate read and reply.
* Report category coverage, average task-weighted path Brier, exact
  path, prefix matches and terminal marginal Brier and hit. Count ties
  by deterministic lowest lexicographic index for all decoders.
  Report all domains, seen vs unseen training target paths, END strata,
  order sensitivity, cost accounting and losses. Treat trials as repeated
  measurements of one identity. Pair by task for empirical 95% percentile
  intervals with 4,000 resamples and seed 2412632. No tuning on the test.
  Control for architecture by exact per-input agreement. Charge inference
  and grouping separately and report any non-native operations.
* Primary requires an improvement of >=.01 in exact three-action hit
  over both fixed last-category and unmerged transition predictors, no
  higher average path Brier than either and no domain hit reduction >.02.
  Separately compare the paired single Cell, random group mean, best
  validation transition count, and the predetermined direct path models.
  Do not claim actual agent utility, instruction following, successful
  tool use, new information from repeated trials or induced causal roles.
