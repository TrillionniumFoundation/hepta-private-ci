# Floating residual units — additive clarification

This addendum preserves RESULTS_V1.md (SHA-256 30088ad3cdc114a9b8277d35c2431cee1b7104c4e6832ca38147fda60459fd89), FINAL_RECEIPT_V1.json and the original archive byte-for-byte. It clarifies the phrase “maximum raw floating-output residual” in the C04 paragraph; no measurement, case, threshold, algorithm or classification changes.

The floating solver uses Q = 4096, original unnormalized feature rows a = (h_q12 / Q, 1), represented source weights W = head_words / Q, and target y = raw_q24 / Q². Its maximum_output_residual is max |a W_candidate - y|, before the additional row normalization used by the optimizer. Its units are therefore raw Q24 logit units divided by Q²; “raw” in that paragraph means original unnormalized floating rows, not integer raw_q24.

C04's observed maximum_output_residual 4.768226065102123e-7 is in those floating output units. Multiplication by Q² gives an equivalent pre-quantization residual of approximately eight raw Q24 units. This conversion is not an actual quantized candidate prediction: the GD invocation refused at the optimizer stage before integer finalization, so it produced no accepted candidate artifact. The original strict floating gate was |residual| <= 1e-10 * (1 + |target|), with target in the same normalized output units.

The same explicit distinction must be retained when designing an integer-statistics learner: with raw feature a_q12 = (h_q12, Q) and head_words as the parameter matrix, actual raw logits satisfy y_q24 = a_q12 head_words. A ridge statistic using raw a_q12 and raw_q24 targets cannot substitute normalized real-row values without also converting its regularization, budgets and parameter units.

This is a documentation-only clarification. No further test or numerical invocation was performed after the completed campaign and fix/fmt.
