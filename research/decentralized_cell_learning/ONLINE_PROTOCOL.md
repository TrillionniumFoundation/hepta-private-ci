# Prequential replay of public teacher observations

This protocol is fixed before the new replay executes. It uses the already
identified historical MASSIVE fixture, not new users, new teacher calls, a fresh
hidden evaluation, or an observed real-time arrival sequence.

## Question

Can a fixed-representation Cell update analytically after feedback while making
each prediction before that task's feedback is released? Does accepting every
teacher proposal differ from admitting only externally validated proposals?

## Fixed design

- Start from the same 114 admitted training demonstrations, 63 Q24 features,
  60 action targets, zero prior and ridge strength 4, including the bias.
- Replay the 2,318 nonduplicate historical test instances. Group all translations
  with the same `source_id` into one event. Predict every member before revealing
  any outcome or applying any update from that event.
- Order source clusters using NumPy seeds 7, 19, 41, 73 and 101. These are declared
  synthetic replay orders; source IDs are not timestamps.
- Retain a frozen initial readout and two independent online learners:
  `validated` admits an instance only if at least one cached teacher chose the
  benchmark-correct action; `unvalidated` uses the majority of available cached
  teacher actions, breaking ties by teacher-column order. Invalid/unavailable
  actions are ignored. A wrong majority is still admitted by `unvalidated`.
- Benchmark labels are an explicitly idealized outcome validator. Teacher
  proposals become available for learning only after all student predictions in
  the event. Neither learner reads future outcomes to select updates or settings.
- Update each learner by the Sherman-Morrison/RLS formulas, without BP, inverse
  resets, a changing regularizer, or a new representation. Check coefficients
  against an independently reconstructed batch ridge solution every 32 clusters
  and at the end; maximum absolute discrepancy must be at most 1e-9.
- Report pre-feedback correct counts, equal-cluster mean accuracy, all event
  predictions, admitted/correct/incorrect proposal counts, update time and
  validation time separately. Keep every seed. No significance or independent
  sample claim follows from five orders of the same correlated panel.
- The final updated model may be evaluated on the old development panel only as
  a retained-panel observation. The replayed test panel has now supplied training
  feedback and is not an unseen final evaluation set.
- For the preselected seed 41, compile both final learners through the already
  built native batch adapter, using the actual accumulated per-language rows.
  Retain the full response losslessly. Compare native f64 parameters to the batch
  reference, and independently evaluate all native Q24 development scores using
  integer products and truncation toward zero. Keep any refusal or mismatch.
- Native work is a candidate numerical qualification, not artifact publication,
  owner authorization, online user collection, or a proof-of-useful-work reward.

There is no optimizer tuning, threshold search, new BP speed comparison or model
selection using replay results. All input/loading, Python update/check work,
native process/JSON costs and complete runner wall time are recorded at their
actual boundaries. Teacher/encoder generation remains historical and excluded.
