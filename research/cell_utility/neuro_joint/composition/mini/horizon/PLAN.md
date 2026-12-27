# How much can the current visible state predict?

Re-use only the previously exposed three simulated Mini archives and
the exact disjoint fit, validation and evaluation identities of the
[three-step experiment](../README.md). All results are exploratory.
No account, text, arguments, reward, external tools or new sources.

## Causal cuts

Run three independent trials per design at the second, fifth (primary)
or eighth scorable assistant action. A trial is never reused within a
given design and no states transfer across designs. Issue immediately
after the specified action without looking for any next event. If the
record ends first, log an unavailable forecast for that trial. Include
the full task and trial ledger, the proportion reaching the cut, two
scores for path hit (task-weighted among active trials and task-weighted
with unavailable trials counted as misses), and a separate matched
diagnostic on trials reaching all three cuts. Never give credit for
predicting termination after a record is already known to have ended.
Keep trials ending exactly at the cut as genuine forecasts of three ENDs.
Use the same three-action target encoding, including absorbing END.

## Fixed representations and comparisons

At each cut use a nested sequence of information sets, with no domain,
task, source or clock input. The empty key predicts marginal frequencies.
Then use last category, last ordered category pair, all categories up
to the cut, and a richer sequence. For each already seen assistant action
the richer key adds whether the preceding visible event was a tool,
whether multiple calls occurred and whether its first named tool
appeared as a previous first named assistant call. Equality only, no raw
name beyond the same action-family rule. Collapse the redundant full
history level when the cut is 2.

* On the evaluation panel compute the sharp **empirical** maximum
  path hit and minimum Brier for a deterministic classifier constrained
  to each input representation. Account for repeated trials and show
  group occupancy, singleton tasks, unseen keys, and an explicitly
  unavailable domain-aware diagnostic. These oracles read labels and
  must never be used to fit, select or route any predictor.
* Fit direct path frequencies on fit episodes and back off through the
  hierarchy. Take frequency per active fit trial, smooth global counts
  by one per path, then add alpha times the preceding coarser distribution
  at each narrower level. Unseen keys inherit the parent distribution.
  Use alpha in {1,4,16,64} and allow a complete fallback to any
  coarser level. Select by validation task Brier independently for
  the pair-limited and full-information models, ties coarser then smaller
  alpha. Show fixed alpha=4 for every level, copy last category,
  and the original direct-pair and Ward-8 transition procedures with
  the same training cut. Compare top paths and Brier, not raw latency.
* Make all test forecasts before calculating the retrospective ceilings.
  Altering unseen suffixes must not change an issued forecast.
  Compute 4,000 task-paired bootstrap draws, seed 2412633, for the full
  minus pair comparison. Primary requires at least .01 higher active
  path hit with no Brier loss, no domain hit drop over .02 and no
  population hit loss at the fifth action. Report all failed criteria,
  missing data, early END and the two sensitivity cuts.

Interpret differences across cuts cautiously. Predictions shift in
time as well as information, and the common-trial subset is selected
using the future. Measure simulated action predictability only.
