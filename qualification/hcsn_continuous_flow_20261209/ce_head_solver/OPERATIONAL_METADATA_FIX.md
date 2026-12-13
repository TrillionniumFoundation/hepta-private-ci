# Quality v3: preserve the current identity's metadata for identical heads

This create-only copy is prepared before either quality stage executes. The
fixed QUALITY_PROTOCOL.md is byte-identical to its reviewed predecessor, SHA256
`1de8bee84b969a42034292bc41912acf32cae53cbd039e3fa4ff49cbf5908e16`.
All 18 solver sources/results, starts, budgets, gates, calibration, selection,
frozen evaluation panel, raw logits and numeric metrics remain unchanged.

When two candidate identities have the same materialized head SHA, the native
evaluation is correctly reused. The previous implementation also copied the
earlier identity's `solver_converged` and `calibrated_flag` fields. Those fields
describe how each identity was obtained, not the common head bytes, and need not
coincide. Version 3 overrides these two fields from the current frozen selection
entry. This is the only executable change. All other source text is unchanged.

No test/validation outcome motivated the correction. It does not add any new
fit, selection, calibration or model evaluation. Old sources are retained.

Predecessor runner SHA256:
`3032a79c965bb153e612407e1ff500de16eaf62c6e0cdad66db19b737e26a292`

New runner SHA256:
`b8aad154a88b20d855db2d930d5cc845e261c9fad7111f7673e2033711099ff3`
