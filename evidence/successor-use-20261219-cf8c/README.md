# Original recipient prediction: scoped normal qualification

This candidate is based on Hepta `47601b765ac1f6831bb0403a64cb42200729850b`. It adds an original `VerifiedUseToken`-protected bounded terminal prediction consumer and one normal integration test. It reuses the existing Memory, training and evaluation Ledger, learning artifact owner, recipient relation, and `FinalUseAuthority`. It creates no product issuer, parallel authority registry, payment grant, or settlement receipt. Exact new callers are registered in the existing inventories; the B4 rules are not relaxed.

## Executed evidence

On ai395, original durable job `1a2916f90c4-774e-ac82` succeeded with exit 0 and complete, durable output. Nextest run `2f4e0a95-352b-46ad-ae4a-9c512e29063f` executed exactly two selected normal tests: **2 passed**, **266 excluded by the selector**, no retries. The test phase took 2.447 seconds. The initial dependency/test compilation took 50m55s; this is not a long-running workload or performance experiment.

```sh
just test --locked -p codex-hepta-agentd --lib -E 'test(=cross_owner_terminal::tests::final_use::recipient_consumes_original_prediction_and_reopen_retains_single_claim) | test(=cross_owner_terminal::tests::two_actual_owners_use_immutable_model_after_separate_grants_then_b_revokes)' --test-threads 1 --retries 0 --no-tests fail --status-level pass --final-status-level pass --color never
```

The exact toolchain is Rust 1.96.0, nextest 0.9.151, and the repository local profile. Build concurrency was 1, with a 100% CPU quota and 3 GiB memory limit. The original request/result records bind the executed seven source files and unchanged Cargo, toolchain, and Bazel locks. The original preflight stdout is also retained, including the observed nextest version and formatter result. The child stdout was empty; `native-driver.stdout.log.gz` contains the enclosing driver records. `native.stderr.log.gz` retains the complete native compiler and nextest output. The list of excluded tests in that output is not execution evidence for those tests.

`verify_hepta_callers.py verify` passed. The initial unmodified kernel-map freshness script failed because the checkout was shallow. That original failed record is retained. A subsequent ordinary `git fetch --filter=blob:none --deepen=16000 --no-tags origin 47601b765ac1f6831bb0403a64cb42200729850b` completed, Git reported a non-shallow repository, the original source anchor was proven an ancestor by Git, and the same `verify_kernel_authority_map_freshness.py --expected-sha 47601b765ac1f6831bb0403a64cb42200729850b` passed. No shallow file, ancestor record, authority map, or gate was fabricated or weakened.

## Version and scope boundaries

Immediately before publication, main had advanced to `8e76d87df1a8d8d62b49565137b79d6ed58aee7c`, exactly one descendant commit adding four Cell population tool files. Those files are listed in `latest-main-delta.json`; the seven modified source paths, dependency locks, AGENTS, and workflow files were unchanged. The executed candidate remains pinned to 47601; the results are not relabeled as tests of the newer main.

This evidence establishes an original-token-protected terminal prediction and normal original-owner claim retention across reopen, plus the existing normal cross-owner lifecycle. It does **not** establish ordinary daemon bootstrap, one shared training/publication/successor run, real LLM qualification, independent recipient daemon operation, production user authorization, distributed finality, economic settlement, release qualification, or full CI. Separate bootstrap/transport/training/resident experiments are excluded from this commit.

The fixed source inventory contains 73 workflow files. The proposed branch `fix/chain-hepta-20261219-cf8c` matches none of their push triggers: branch filters select main, work/automation-taskflow-durable-causal-chain, or **full-ci**; the remaining push triggers select release tags. This is a source trigger review, not an assertion that any CI ran. No PR or workflow dispatch is part of this change.

All raw records are gzip-compressed without changing their decompressed bytes, including original EOF newlines. `manifest.json` gives both stored and decompressed SHA-256/byte counts and source before/after identities. To inspect a record, use `gzip -dc <record>.gz`; verify the decompressed SHA-256 against `manifest.json`. No negative or attack-reproduction test suite was executed for this candidate.
