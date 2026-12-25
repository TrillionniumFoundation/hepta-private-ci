# Does conditional risk change the learned causal portfolio?

Use only the public GRID training and tuning summaries in [pooled-source.json](pooled-source.json).
The previous reduced-model results are known, including failures of unconstrained
feedback. The holdout procedure in [NINE.md](NINE.md) is independent and locked.
No data from that test is available to this run.

* Use one measured bit per date in addition to the public command and compatible colors.
  At the original four dates use light, energy, motion and energy in order, split
  at training medians (ties to low). The state contains the complete observed bit
  prefix and text signals. The three physical endowments are the common training
  means of the three targets. Use the mean squared errors at this start as their
  scales. For suffix probabilities keep the old grammar and floor.
* All members of each prefix receive exactly the same decision and offer.
  Group the empirical distribution of possible continuations at each such prefix.
  Random expiry remains uniform across the four dates, revealed after the trade.
  Apply a monotone risk transform at each node, including the unseen payoff at
  that date and the values of possible surviving children. Require equality
  with the flat root for a common transform. Show an example where the variable
  transform does not reduce to a terminal transform. Keep true labels out of the
  control network and use a separate graph for conditional valuation.
* Compare four training objectives. Mean, constant risk, a terminal transformation
  with coefficients changing by bit, and recursive transformation with those
  same coefficients. For the last two, low and high use .15 and .75 respectively.
  The root and constant coefficient are .45. Use
  U_b(y) = y − b (sqrt((y − .6)^2 + .35^2) − .35).
  Compare policies on all four criteria. Use the recursive root as primary.
  Average the three independent runs' root values for descriptive contrasts.
* Use the reduced paired leakage and two-sided models. Make all proposals and
  exchange signals functions of the available history. Use a learned common
  capital calendar with response through exchanges of adjacent dates. Allow
  three pairings over different dates. Each date has two disjoint pairs.
  Require exactly the same total expenditure on each day and the same terminal
  shares with and without feedback in the same fitted network. Use Q24 lots
  in evaluation. Report integer intervention effects and compare against the
  unchanged endowment. Repricing uses numerical lots, without HIA for this run.
* Three matched starts (6101 to 6103), two bodies and four objectives give 24 fits.
  Use full batches of 7,680 examples for 192 AdamW updates, globally clipping
  each network at 1. Report step 192, no selection. Recompute the empirical
  conditional distributions on the 3,072 tuning cases only for evaluation.
  Check grouped aggregation against explicit conditional sums and verify
  derivatives. T4 preferred, 300 seconds, under 256 KiB source, private execution
  and aggregate numerical output. If no dispatch takes place the same problem
  can run on the local CPU. No transfer of model assets, media, identities or
  project records. No inference of generalization from the four tuning speakers.
