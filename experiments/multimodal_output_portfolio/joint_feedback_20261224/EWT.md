# English prefix experiment, locked before EWT scores

Question. Can a text proposal learn a useful distribution away from the eight familiar
prompts and does its risk objective require a separate map back to probabilities?
The RAVDESS failure and both offsets are already public in this branch. All transfers
to old recordings are exploratory. No claim about independent speech recognition.
The written channel is provided, with one visible character per input frame.

* Use Universal Dependencies English EWT release r2.16, official train/dev/test CoNLL-U.
  Read only sentence text from the metadata. Lowercase ASCII letters and spaces,
  remove other characters, collapse spaces and trim. Count and exclude any sentence
  containing one of the first 16 normalized characters in sequence of any of the
  twelve CREMA-D or two RAVDESS prompts. Keep the first occurrence of each normalized
  sentence in split order. No cross-sentence windows. Test one initial 16-character
  window per eligible sentence and separately the subset absent in train at length 16.
* At t in {4,5,6,8} use only the first t characters to forecast positions 9 through 16,
  as eight categorical distributions. At evaluation never feed earlier correct future
  characters into later predictions. Train on legal 16-character spans inside training
  sentences. Baselines are a marginal prior and a suffix count table smoothed toward
  shorter contexts. Use all suffix lengths up to t, adding 12 observations worth of
  the parent probability vector to each nonempty context. Prior adds one per letter.
* Match leaky and centered bilateral reissue encoders on learned parameters, sample
  order, seeds 6101 through 6103 and updates. Cross both with ordinary log score and
  an equal mixture of the two bounded preferences in BOUNDED_ZH.md (ratio 4),
  applied separately to 1 + log(q_correct)/log(27). Report risky actions both raw and
  after undoing the loss link. Fix 1024 steps of AdamW, batch 256, learning rate
  .003, gradient norm clip 1. Last step only. Record runtime and development scores.
* Primary text endpoint is equal-date mean held-out log loss in nats per character.
  Include half Brier, character accuracy and exact eight-position accuracy. Retain
  every body, score and seed. Fixed transfer proposal uses suffix counts when the
  visible prefix matches no training script, unchanged neural proposal otherwise.
  Do not select a rule on transfer outcomes.
* No upstream text, checkpoints or per-example outputs in git. Publish aggregate
  comparisons and reproducible source references. The discrete score isolates
  marginal calibration and does not replace the global utility for delivered outputs.
