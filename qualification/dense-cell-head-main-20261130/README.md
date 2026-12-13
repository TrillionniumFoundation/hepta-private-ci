# Bounded dense Cell head: original-workspace qualification

This stage makes the existing affine `CellHeadV1` trainable: a bounded parent-regularized ridge solver fits action and value rows, freezes a canonical Q24 artifact, and cold-loads it for the existing integer `head.evaluate` path. The uncertainty row, uncertainty bias and abstention threshold remain frozen. It is a separate family from the diagonal readout.

## Source boundary

The publication base is [PR #7593](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7593), commit `3c5f3cccf670c3e34ccd343ea5405313c936b0dc`, tree `5b12d543e98ea5b813983d8e734682e0e956e1e3`. This stage adds five dense implementation/test modules and the public-digits example, with additive exports in `hepta-neuron/src/lib.rs`. It changes no dependency manifest, lockfile, old diagonal learner or default activation. The baseline research used main `d28e19fb275915ec6336ca8c0e2a4d87ad871975`; its two implementation commits and exact source snapshots remain in the archive.

The pre-change probe fixes `x1=0` and varies `x2`, showing that a diagonal `y1=w1*x1+b1` cannot fit both target values. The pre-existing full affine head could represent the mapping, but had no corresponding fitter. This counterexample is a passing capability-gap assertion, not a failed test relabeled as success.

The objective is `SUM_i ||W[x_i;1]-y_i||² + lambda ||W-W_parent||²`, including bias regularization. Bounds are 64 input features, 256 training rows and 16 actions. FP64 solve/condition/residual checks run off consensus; Q24 freezing and original integer evaluation preserve the existing head contract. The maximum logical FP64 payload bound is 87,360 bytes and the declared multiply-add term count is 2,098,915. Those figures exclude input storage, Q24 arrays, allocator overhead, process RSS and complete workflow cost.

## Executed checks and source identity

| Phase | Original command | Observation |
| --- | --- | --- |
| Baseline counterexample | `just test --locked -p codex-hepta-neuron --retries 0 -E 'test(fixed_diagonal_counterexample_before_dense_training)' --no-capture` | Passed; diagonal restriction retained as evidence |
| Standalone artifact stage | `just test --locked -p codex-hepta-neuron --retries 0` | 146 passed, 0 skipped |
| Standalone ridge stage | Same original project command | 156 passed, 0 skipped |
| Integrated package | Same original project command | **227 passed, 0 skipped**, exit 0 |
| Lint/fix | `just fix -p codex-hepta-neuron` | Exit 0 |
| Format and format check | `just fmt`; `just fmt --check` | Both exit 0 |

The integrated run used the original Cargo workspace and lockfile, two build jobs, and no Cargo profile overrides. Following `AGENTS.md`, tests ran before fix/format and were not repeated afterward. `EXECUTION.tar.xz` contains the **exact tested source** and the **separate final source**, each with its complete 72-file package/build manifest, plus complete command receipts and logs. The snapshots differ in 6 files; this report does not transfer execution hashes onto the post-format bytes.

`EXECUTION.tar.xz` is 235,188 bytes, SHA-256 `2c662592d9ea5dd3931cca9287328c2bd77fea955034851796345d8f39ca6466`. All 275 file members were read back and compared byte-for-byte and by SHA-256 with the source inputs. `MANIFEST.json` inventories 274 payload members; its own SHA-256 is recorded in `OBSERVATION.json`. The archive preserves the baseline probe/log/receipt, both research-stage source snapshots and patch/test evidence, and all integrated test/fix/format logs, receipts and snapshots.

## Public-digits observation

See [PUBLIC_DIGITS.md](PUBLIC_DIGITS.md) for the frozen protocol, source attribution, every control, accounting formula and limitation. On the predeclared 250-row held-out split, ridge and the specified exact-line-search full-batch linear-head GD baseline both scored **232/250 (92.8%)**. Retention fell from **194/200 (97%) to 184/200 (92%)**, exactly the inclusive five-percentage-point limit. This is learning with observed forgetting.

Seven fixed pairs measured median complete-child CPU times of **9.311 ms for ridge** and **227.780 ms for GD**; the median paired ratio was **24.4035**. Adding the separately measured common preparation/parent and required reference-ridge costs gives an explicit accounting ratio of **2.60265**, not a separately repeated end-to-end experiment. All attempts and unsuccessful GD checkpoints remain retained. This compares one bounded affine quadratic problem with one defined GD baseline; it does not establish a general advantage over backpropagation, all optimizers or large nonlinear model training.

The repository's source-and-results archive is 279,376 bytes, SHA-256 `53ba736305aa385595811328282dcd94e4fb36d81f06db122e0908744e504dd7`. Its 255 members retain 254 original files and add one subset manifest; it omits only the original ELF. The full 1,839,495-byte archive, including that ELF, has SHA-256 `863eff6fc308f928086196973fa604d71b6a0db98ffa89d1565e6f19c224cc58` and is retained as a separate research attachment. The exact executed unformatted example is preserved there; this stage's formatted example has not been substituted into the historical measurements.

## Remaining boundaries

A fit receipt records supplied provenance and numerical diagnostics; it is not source permission, proof that an independent optimizer ran, statistical independence, adoption authority or useful-work acceptance. This stage contains no real-user capture, active production owner assembly, cross-user deployment, network training, learned encoder, circuit emergence, reward authorization or foundation-model claim. The separately developed owner-bound contextual adapter is outside this publication stage.
