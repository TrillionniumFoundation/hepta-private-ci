# Safe-action Q weight compilation on the original TRAIN64 reference

This sub-bundle records one successful direct parameter compiler, its complete
native qualification, and one isolated full Runtime artifact/guard/inverse
roundtrip. It is intended to accompany the separately frozen, information-matched
gradient comparison in the enclosing research PR.

The input is the true trained fit53 checkpoint **608e**, not the historically
edited d64 research baseline. A single LP changed **79 binary64 words** within
the 147 permitted Q-readout coordinates. All **4,177 protected neural words**
and the rest of the checkpoint were preserved. The actual candidate **325a**
passed all **29,215 States across the 64 original TRAIN schedules**. Its uniform
cohort value gain is enclosed by **[0.010424404781147182,
0.010424404782317773]** in the complete owner call. There are **20 strictly
positive roots and 44 exactly unchanged roots**, with **1,131 action changes**.

The fixed environment is the independently supplied, exactly row-normalized
historical benchmark T and TRAIN-fitted C reference. Action fees remain in the
value. The extra edit fee was declared zero and was not independently calibrated.
The result is not a fresh holdout, market guarantee, general NDU certificate,
or a claim of globally minimum sparse edits.

## Evidence map

| Directory | Content |
|---|---|
| `compiler/` | Pre-execution theorem, controls, frozen plan, exact safe-action construction, one LP proposal, all source and result identities |
| `native/` | One fixed candidate, 32 actual reader calls covering all 64 TRAIN worlds, independent rational graph checks, original receipts |
| `owner/` | Complete 64-world Rust owner call, 158 checks, candidate and exact inverse receipts, durable completion, timeout-only transport correction |
| `readback/` | Complete 79-word patch, reconstruction utility, exact artifact manifests, all 288 retained source/output file hashes |
| `independent_review/` | Independent compact arithmetic and field-identity review; its deliberately narrower scope is explicit |

The raw request/response streams remain at the pinned ROG paths. The complete
snapshot contains **288 files and 116,573,168 bytes**. The archive manifest is
`readback/RAW_EVIDENCE_MANIFEST.json`, SHA
`813fb7df10f8d99b344d86242382421ae15ad1011dd896bec0e9d961d1fc2b47`.
This small sub-bundle does not duplicate those streams or the original checkpoint.

Run `python3 verify_bundle.py` for an offline, standard-library-only consistency
check. This checks the saved exact patch, all per-world quality comparisons,
means, budgets, inverse patch, file identities and scope flags. It does not
rerun the neural model or substitute for the retained native execution.

With the exact original model available, additionally run:

```sh
python3 readback/reconstruct_candidate.py ORIGINAL_TRAINED_MODEL.json readback/EXACT_PARAMETER_PATCH.json reconstructed_candidate.json
```

The utility checks the original full JSON SHA, every expected old word, the
147-coordinate allowlist, exact budgets, all protected words and the complete
candidate JSON SHA. It writes a new file exclusively and never edits its input.

See `REPORT.zh.md` for the reasoning, costs, measured results and remaining limits.
