# Independent root review of the BP-free growing-basis theorem

Reviewed complete original: DERIVATION_V1.md, 21,970 bytes, SHA256 1e3c51aaa1f5ab66f2aac5554c48597e3d51b3123625f004ec271737668db3b4. This review adds no model invocation, numerical trial, statistical dataset or training run.

## Mathematical result

The orthogonal-series risk identity is valid under the stated fixed-law iid, jointly bounded target vector, specified complete population-orthonormal basis, and deterministic truncation hypotheses. Cross-coordinate coefficient dependence does not introduce integrated cross terms because basis orthogonality is sufficient. Bounding the whole target vector by M correctly gives M²m/n rather than an additional output-dimension factor.

The deterministic scalar-grid bound correctly includes the possible estimation/rounding cross term. Projection of empirical vectors onto the known M-ball is nonexpansive relative to each true coefficient; the upper bound remains valid while the original exact unbiased identity no longer applies to projected estimates. Quantization of authoritative running sums would require a separate accumulation argument. The explicit intermediate error eta and deployment discrepancy zeta are necessary implementation conditions, not measured zeros.

The fixed-grid constant-target example, unequal-size shard weighting, duplicate identity limitation, and inability to recover an unseen old feature from prefix moments are consistent. The independent random-truncation counterexample uses summable exceptional probabilities but nonvanishing expected dimension ratio; almost-sure schedule control alone cannot prove expected-risk convergence.

The Haar completeness argument and sparse nonzero operation count are valid for the specified known uniform law and complete level cutoff. They do not imply efficient population normalization for arbitrary user contexts. The iid prequential consequence follows from a fresh independent observation and Cesaro averaging; it is an expected excess-risk statement, not adversarial pathwise regret.

## Acceptance and practical scope

Accepted as a constructive existence theorem for BP-free, growing-representation L2 consistency under explicit assumptions. The source-bound current Memory limits and Q12 implementation gap are retained. No statement of foundation-model achievement, automatic teacher-quality selection, uniform feedback gain, cryptographic research, production utility or measured speed advantage is inferred. A shrinking L2 error does not supply a uniform circuit-drift bound. Existing positive prefix-objective improvements and the adverse eight-step deployed-regret observation remain unchanged.
