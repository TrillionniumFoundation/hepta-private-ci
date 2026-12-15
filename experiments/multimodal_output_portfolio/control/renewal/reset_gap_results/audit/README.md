# Independent replay of the saved fixed-gap draws

`audit_reset_gap_saved_draws.py` and `gap_saved_draw_replay.json` preserve the exact source and original completed receipt. The audit reused all 196,608 retained draws, checked six original manifest members and eight source bindings, and independently recomputed the five law scores, count histograms, nine ratio-gradient estimates, covariance, standard error and effective sample size. It imported no production sampler or estimator and made no new draws.

The observed platform reports NumPy long double as `float128` storage with `nmant=63`; this must not be described as IEEE binary128 arithmetic. The largest saved-score difference was 8.22605872308202e-15 and the largest gradient-estimate difference was 3.9436227720901496e-15. The original statistical acceptance decisions were reproduced; this is arithmetic replay, not an additional independent Monte Carlo trial or confidence theorem.

The source retains its original temporary execution paths. Publication does not edit that frozen provenance or rerun it. The invalid/range contract counts were checked against the recorded source/results; the 15 original calls were not repeated. No neural training, natural-media claim or floating-point enclosure follows.
