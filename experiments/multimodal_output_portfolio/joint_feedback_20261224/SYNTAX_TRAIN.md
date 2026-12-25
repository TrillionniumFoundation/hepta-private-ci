# Structured GRID training, development schedule

The zero-shot comparison is complete in 5b9076ea. Stage one is a forecast study
before control. Lock model evaluations on the tuning group here. Training and
tuning groups are for method development. No scoring on the last nine subjects.
The task [definition](SYNTAX.md) and [input timing](SPOKEN_TIMING.md) stand.

* Split 1 through 20 for training, 22 through 25 for tuning. Report overlap of
  complete written inputs at 16 characters as well as output support. Sample
  training subjects uniformly, then examples uniformly within subject.
* Train width 32 encoders with a common 96-dimensional readout. The learned
  leakage cell and the centered reissue use the same weights at initialization,
  an input map and recurrent mixing. Also train a 32-wide GRU. Use 1,536 AdamW
  steps (128 recordings each, feedback at every one of four dates), gradient
  clipping at 1 and learning rate .002. Last update only. Pair the minibatch
  schedule on 6101, 6102 and 6103. Do not select the best seed.
* Study five input settings per body. Full, supplied text only, text plus observed
  audio validity, full with measured sound and bands removed but validity kept,
  and full with vision and motion removed. Report all three physical errors too.
  In an ablation forbid use of any suppressed channel as a residual anchor.
* Minimize whole suffix NLL plus the mean of three MSEs divided by the corresponding
  squared training residual scales. Hard grammar masks are computed solely on
  visible text. Clip final physical offers to [0,1]. Anchors are the last observed
  picture and average visible motion when available, and training target means
  otherwise. Energy uses the training target mean. Keep training statistics fixed.
* Grammar controls are a uniform grammar and a smoothed suffix frequency model
  using only the training data, with 32 observations of the uniform grammar per
  prefix. Record full-string hits with joint mode, characters with marginal modes,
  both outcomes for the two supported alternatives, and probability errors.
  Primary development text comparison is full input versus text only for each
  body under equal-date whole suffix NLL. The alternative no-audio and no-video
  arms are not a factorial causal decomposition. All tuning summaries are descriptive.
* A separate no-explicit-validity comparison zeroes the supplied validity bits on
  otherwise full inputs. Zero-coded absent values can still reveal missingness.
  Treat this as a sixth arm per body and retain every fit. This is a representational
  test, not a claim that all timing information has been removed.
