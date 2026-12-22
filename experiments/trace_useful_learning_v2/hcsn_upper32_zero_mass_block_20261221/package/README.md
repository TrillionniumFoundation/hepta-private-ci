# Upper32 zero-mass block evidence — 2026-12-21

This is the complete evidence capsule for the single frozen analytical run `upper32-zero-mass-block-round0-d01ae8c518bc-v1`. It contains no new native forward or training run.

Start with [the Chinese result and scope report](run/RESULTS_AND_LIMITS_20261221_ZH.md), then [the executed report](run/execution-v1/REPORT.json), [all checks](run/execution-v1/CHECKS.json), [all output pins](run/execution-v1/OUTPUT_MANIFEST.json), and [the independent saved-file readback](run/POST_RUN_READBACK.json). All 8 candidates, 32 samples, 4 upper cells and the 80-step domain are retained. The 9 NPZ files contain all 211 planned arrays, including both coefficient modes, worst column-pair witnesses, mass defects and the 80-step zero-initial-state control.

The frozen [derivation](plan/ZERO_MASS_BLOCK_DERIVATION_20261221_ZH.md), [protocol](plan/PROTOCOL.md), [implementation](run/block_diagnostics_v1.py), [shape budget](run/OUTPUT_SHAPES.json), and [static mathematical review](run/INDEPENDENT_MATH_REVIEW_20261221_ZH.md) preserve pre-execution scope. Historical `scientific_execution_started=false` in a freeze is deliberately unchanged; the later launch/result records establish the actual successful execution.

The 25- and 40-step mixing coefficients provide only tiny additional tightening relative to the same block forcing with contraction disabled; the 80-step bounds are exactly equal because initial error is zero. This is a posterior saved-control population diagnostic, not a prospective feature/CE qualification, a strict native-rounding proof, or evidence of joint nonlinear-feedback contraction.

Inputs are bound by hashes and refer to the separately delivered native-population and population-analysis-recovery capsules. They are not duplicated here. The failed earlier all32 ENOSPC attempt remains in the recovery capsule. This new block run has one attempt and zero retries. Packing and transport are not counted as scientific execution.

`PACKAGE_MANIFEST.json` lists every content file. Preserve all regular members and their paths; do not execute archived code during import. Git publication may store the members without a duplicate copy of the compressed archive.
