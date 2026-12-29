# Saved-word C0 stability analysis

This is a completed bounded analysis of existing scientific returns, not a new model/native/FD/VJP run.

Start with `THEORY_ZH.md` and `STABILITY_CONTRACT.json`. The complete numerical result is `first_analysis_v1/RESULT.json`. Per-step evidence is in `C0_ORIGINAL_INPUTS.json` and `C0_CERTIFICATES.json`; action and tree certificates are separate.

The three Python modules import only the standard library and each other. Sixteen original files are fixed by `INPUT_BINDING.json`, checked before and after, and never modified. Original absolute paths retain provenance. The final archive map identifies byte-identical archived copies; it does not change the original input binding or imply a second analysis run.

All interval endpoints use exact rational arithmetic with directed 200-bit rounding. Decimal displays are approximations. Candidate imports, platform exp/log/tanh calls, model/native execution, new target reads and scientific finite differences are zero.

The finite reference graphs hold original state-derived coefficients, increments and action log words fixed. They use exact saved gross qualities and the stated fee-word semantics. This does not certify the complete generation-network IEEE graph, future states, external physical CE, generalization or hardware costs.

`RUN_REQUEST.json`, `RUN_RECEIPT.json`, original stdout/stderr, source manifest, process record and all 1812 checks preserve the actual pure-analysis execution. A separate source-formula binding confirms the original cubic solver definition without importing it.
