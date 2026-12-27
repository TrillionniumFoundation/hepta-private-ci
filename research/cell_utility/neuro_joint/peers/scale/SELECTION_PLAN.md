# Can an individual receiver recognize helpful coalitions before use?

Reuse the [fixed disjoint roster](PLAN.md). Use only keys 0..47 for fitting.
Use each receiver's next nine archived trials (positions 48..56, one per
distinct task for that receiver) to choose a coalition of helpers. Keep
the last 57 task identities strictly for scoring. These are exposed tasks,
not a new independent test. Never re-fit the chosen heads with validation
labels. Use all three fixed assignment shifts 0, 1 and 5. Report the primary
zero shift separately, no choice between runs. Unit of loss is one task.

* Check all 2048 subsets, including no helper and all 11. Choose the minimum
  validation loss subset, breaking ties within 1e-12 by smaller cardinality
  then lower bit mask. Include the best subset of at most two helpers, a
  greedy forward rule (accept only strict improvement over 1e-12), and an
  oracle minimum of the *score* subset losses for diagnosis only.
* Compare local, all, validation-selected, greedy, limited and exponential
  averaging of all subsets with uniform prior and rate 1/2, updating after
  each validation task. Include a distribution-free three-way decision:
  choose a subset only if its paired loss improves over local AND full by
  enough for a union bound at alpha .05 over all 4096 comparisons. Otherwise
  abstain and use local. Derive the consequence of the sample size.
* For the primary greedy rule require lower task Brier than both local and
  full, negative paired 95% intervals by source, no lower hit rate than
  local and at most two helpers on average. Also give the average and
  range of selected degrees, validation optimism (reported gain over local
  minus actual score gain), and selected masks common across the nine
  leave-one-validation-task-out variants. Show the fraction of individual
  candidate additions whose signs agree from validation to score. For the
  other arms report limitations, conditional comparisons and fail cases.
  Keep earlier bootstrap procedure and baseline checks. No action execution
  or release of per-recipient choices. A compact final graph must not be
  credited for communication saved during exhaustive selection.
