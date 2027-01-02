# Independent Temporal log-tau review artifact

The three original files listed in MANIFEST.json are frozen bytes from one successful functions.exec JavaScript BigInt execution. RESULT.json is the original result, not a Node.js, Python, Rust, or HIA result.

- LOG_TAU_INDEPENDENT_REVIEW_ZH.md: analytic derivation, legal-domain bounds, rounding counterexamples, and qualification limits.
- check_log_tau_v3_v4.js: self-contained checkTemporalLogTauV3V4 function definition.
- RESULT.json: full original exact-arithmetic checking result.
- MANIFEST.json: original artifact lengths and SHA256 values.
- run_checker.cjs: optional standalone Node.js replay wrapper. It first verifies the original frozen files, invokes the same checker, and labels its output as a replay.

Optional replay, from this directory:

```sh
node run_checker.cjs > REPLAY.json
```

Keep REPLAY.json separate from RESULT.json. The replay covers the same finite cases and does not add independent samples, native executions, compiler qualification, cost measurements, or checkpoint qualification.

The wrapper was added after the original check and has not been executed. The restored three original files were byte-checked using Python hashlib; that file verification is not a new numerical panel. The report's environment-offline sentence describes the time of the original BigInt execution.

The raw response variable G approximates the unquantized shadow log-tau response. The proposed version4 H-filter and the earlier version3 direct-G truncation have different rounding semantics. Their result/checkpoint identities must remain separate.
