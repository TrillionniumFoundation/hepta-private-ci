# Retention correction: independent follow-up review

The four exact source identities in RETENTION_FIX_REVIEW.json supersede the earlier reviewed snapshot only for this limited correction. The full earlier review and original test records are retained.

The concrete evidence-contract issue is resolved in the reviewed code: only selected test models enable retention; validation remains aggregate plus digest. The output stores int64 targets and predictions, float64 per-target Brier and NLL, uint8 correctness and int64 chunk lengths. This permits reconstruction of chunked aggregate sums and digest input ordering without claiming that full probability vectors are retained. The 257-class test preserves label 256 and reads the actual NPZ back. The 17 expected files correspond to 12 selected neural models, four matched-window bigrams and one shared full-training bigram. Arrays alone occupy approximately 13.3 MB before compression; the complete run must still enforce the actual 32 MiB artifact contract.

The all-four-seed selection barrier remains before test-batch construction. Saving, hashing and array concatenation inside Metrics.save are timed separately; the residual scoring time still includes probability conversion, metrics and retention observation, as the protocol now says. No scientific model, selection rule, target split or ridge objective changed in this correction.

All seven NumPy unit tests were executed independently and passed. All three Python modules parsed successfully. No Torch training, cloud execution, checkpoint qualification or runtime-size claim is made by this source review.
