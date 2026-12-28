# Separate confusing negatives, then calibrate an outside gate

Post-disclosure diagnostic. Keep the exact prior split, labels and raw
outside counts. New representation for this study uses the same 64-dimensional
TF-IDF SVD trained only on development requests, excluding a calibration
reserve. Routing is never consent. No execution, no external validation.

1. Isolate 512 outside instructions from development by the smallest
   hashes of normalized strings with domain 'gate-cal'. Fit vocabulary and
   SVD on the remainder. Inside the rest of development select the first
   4, 16, 64 items from each of the 27 original intents by a new hash,
   charging every fine label. Compare a four-output merged readout and a
   27-output readout on the same rows. Split 27 into two native heads with
   common inputs, statistics, penalty and output scale. Compare to balanced
   four-label regression on these rows with equal total weight per output.
   Report available counts. No hidden ground truth or entity fields.
2. Accept the best target only when it beats the largest outside score
   by strictly more than the nonnegative part of the empirical outside
   margin at rank ceil(513 × .95), one-based. Also report the original
   unthresholded results. Under exchangeability of outside calibration and
   new outside margins given fitting, the probability of a false routing
   is bounded by 5% by the rank argument. The template partition and
   dependence do not ensure that condition. Report empirical failures,
   ties, number of outside labels and each confusing intent.
3. Primary exploratory arm is 64 fine labels per intent with 27 outputs
   and calibration. Compare to the original keyword baseline on pooled
   macro recall and outside errors and require observed outside errors
   below 5% overall. Also report worst fine-intent error among all outside
   labels with at least 20 held examples. Do not choose a winning gate on
   this evaluation set.
