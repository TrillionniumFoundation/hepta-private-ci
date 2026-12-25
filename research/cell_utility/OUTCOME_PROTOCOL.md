# Retrospective outcome check, specification locked before this analysis

Question: can agreement with the frozen imitation head distinguish successful
and failed runs of the same task? This follow-up reuses the **exposed** 55
task groups in [the original split](PROTOCOL.md). The source schema, selected
examples of reward records, reward counts, action summaries including success
strata and group distributions have been inspected. This is not a fresh test.

- Keep every trial. The outcome is the archived terminal binary reward. Use
  all four o4-mini runs per evaluation task. Keep rewards, final status,
  elapsed time, cost and text out of scoring. Include only scorable steps
  defined in the original protocol. No live tools or actions.
- Compare six scores. Use the fraction of exact action matches to the frozen
  parent, pooled and split heads, the fraction of replies, negative step count,
  and a fitted outcome critic. The critic reads only the 64 mean prefix values,
  16 action frequencies and step count divided by 32. Fit a ridge score with
  penalized intercept and penalty 4 to **all** training episodes of the two
  training teachers, including failures. No tuning, model selection or
  recalibration on evaluation groups.
- Primary diagnostic is the mean within-task positive vs negative pair ranking
  accuracy, counting ties as half. Weight mixed-outcome tasks equally and
  report their number. If none exist, return no result. An uninformative
  ordering has expected score 0.5 conditional on outcomes and exchangeability.
- Secondary diagnostic selects the maximal score among each task's four
  recorded attempts and averages their rewards across tasks, averaging ties.
  Compare with uniform choice and hindsight maximum. Report wins and losses
  relative to uniform. This tests sensitivity to ordering logged attempts.
  It cannot rerun an interactive session or undo an executed tool call.
  No score establishes deployment utility, reward, or a new trial.
