# CPU qualification, workflow checkout and historical inputs

[已验证] GitHub Actions job group 52490923799 on 67d1d8a964d60d55c5470eb892e291830b723748 succeeded. The original artifact is included with the metadata from the service. Its 26 named source digests match the later c72a5da4 snapshot used here. The base Actions checkout contains 37 of the 39 history files listed by the original renewal report. The omitted directory has the stochastic renewal qualifier and its stored result. The workflow also covered 13 older analytic files. No GitHub status transfers to a new commit.

[已实现] hcsn-numerics.yml adds the missing directory to the existing sparse checkout. run_cpu.py now checks the pinned 39-file input set before executing and the before and after observations from the renewal qualifier. It includes the selection lock and the new renewal_inputs.json manifest. All original numerical tests, cutoffs, triggers and permissions are unchanged. The resulting list of 67 named digests covers these designated sources and historical objects. It is not a complete bill of materials for the operating system or all imports.

| Local Desktop | Original | Changed | History recorded | Earlier analytic files |
|---|---|---|---|---|
| 256 partial input | 7/8 | 7/8, selection lock only | Fatal missing Markdown input | 4 |
| 258 full renewal history | 8/8 | 8/8 | 39 and 39 | 4 |
| 262 Git sparse-checkout with nine additional files | 8/8 | 8/8 | 37 and 39 | 13 |

[已验证] Each cell above was run on both CPU package stacks. This yields 12 runner calls, four failures and eight passes. The old incomplete-input fixture was our own working subset. It does not describe a failed upstream run. Two other wrapper syntax errors occurred before any tests and are kept separately. For 262, the initial trees had 78 and 79 tracked fixture paths. Actual local git sparse-checkout --cone materialized 76 and 79. All 1,550 risk checks and 195 fixed-point checks passed in each complete replay. For the pinned environment the complete renewal and fixed-point numerical objects agree with the GitHub artifact after excluding environment, elapsed time and history ledger fields. The independent recomputation reads the original 151 binary64 weights, computes the exact rational L1 distance after quantization and checks positive integer mass 2^48.

Run `sha256sum --check SHA256SUMS` followed by `python3 -IBO verify.py | cmp - verified.json`. The checker is data-only. It verifies the original ZIP and all nested section results, compares the receipts and reconstructs the original compressed Desktop summary digests from the losslessly combined captures.xz. Use Python with zlib-compatible compression. To rerun from a full private checkout with matching inputs use the indicated sparse checkout and pinned environment in hcsn-numerics.yml, then the command in the workflow with a fresh output path. The comparison used exact source subsets. It does not recreate the hosted runner.

[未解决 / 纯概念] Independent deployment, model quality improvement, required remote status on the changed tree and unrestricted production use remain outside these tests.
