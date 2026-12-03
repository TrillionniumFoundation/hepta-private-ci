# Native strict subtraction for fixed-feature Cell moments

The code change is `3fd1f756c90aa31a50361cb9b5fed2f9c8f1ef77`, based on `e82bf2fd860385d5ec6f52e61a7fc568a2372c8f`. It adds a strict, immutable contribution-subtraction operation to the existing legacy and action-only moment types. The native package gate ran **328 tests: 328 passed, zero skipped**. Four of those tests are new. This is a numerical primitive qualification, not an online training deployment or a model-quality result.

## Source and public reconstruction

The native source was an independent checkout of `976a066054d7ced46319d8a3d60373b250a46859`, overlaid with the exact e82 Neuron package and the candidate patch. It reused an idle target directory; it did not copy a target tree, build the full workspace, or change the original Memory source.

The full `codex-rs` trees of e82 and public `490a882379046996601a99d3c3b807f75becd921` differ. They must not be represented as the same qualification baseline. Within Neuron, public 490a plus the seven paths in `public-neuron-baseline.patch` is byte-for-byte the complete e82 package. Those seven baseline paths are the existing shared-batch/Circuit implementation, separate from this subtraction change. No Agentd or Automation changes are included by that reconstruction.

`PUBLIC_SOURCE_ANCHOR.json` pins every final Neuron file by Git blob, mode, size and SHA256, and proves equality with all 129 files exported from the final native source. The complete Neuron tree before subtraction is `f8fa03ea1374d148043588ef7e2d516cb3e53b5f`; the final candidate Neuron tree is `229e81fae4d621d0874f3a1735d058c5498f07a6`.

`DEPENDENCY_GIT_IDENTITY.json` compares the full `hepta-infer-core` and `hepta-types` packages, Neuron manifest, workspace Cargo manifest/lock, Cargo configuration, toolchain file, `justfile` and the three command scripts. All 65 paths have identical mode and full Git blob at 976a, e82 and public 490a. The two direct local dependency packages have no additional local dependencies beyond each other. Their complete file sets are 18 and 37 files respectively.

`DEPENDENCY_NATIVE_WORKTREE_IDENTITY.json` is a separate **post-test, read-only** observation of the actual native source directory. All 65 paths have identical mode/blob/SHA256, and both dependency package file sets match exactly. This check did not compile or test anything. Its job `1a239cdf564-e37d-23c8` terminated with exit 0. The raw execution record retains the harmless first rejected host alias as well as the successful configured-host invocation; it is not conflated with a native compile attempt.

The source reconstruction is independently replayable from the public commit:

```sh
git switch --detach 490a882379046996601a99d3c3b807f75becd921
git apply /path/to/public-neuron-baseline.patch
git apply /path/to/subtraction.patch
```

Use a fresh checkout or worktree for replay. The two patch files include full object identities. The historical native runners have machine-specific paths and preconditions; they are evidence of the execution, not a portable installer. No new test run is asserted for a reconstructed checkout, a new main branch, or a later merge.

## What the operation guarantees

Both public types provide:

```rust
pub fn subtract(
    &self,
    contribution: &Self,
) -> Result<Option<Self>, CellHeadRidgeError>
```

The common core requires the exact immutable parent and objective, a nonempty canonical contribution ledger, and full equality of each contribution row identity against a row already present. A row identity binds its ID, input digest and content digest; labels, features and source commitments cannot be replaced while reusing an ID. Action-only subtraction also retains its exact action order, feature binding, target recipe and frozen-head scope.

Every subtraction is checked i128 arithmetic. Unknown rows, duplicate or changed-content contributions, context/generation mismatch, corrupt full-removal matrices, and arithmetic overflow return an error without changing either input object. A complete exact withdrawal returns `None`, preserving the existing prohibition on fitting empty statistics. The code introduces no empty constructor, cross-generation rebase or untrusted deserialization.

For the same fixed feature interpretation, the data matrices satisfy `S_remaining = S_total - S_contribution` and `T_remaining = T_total - T_contribution`. The prior and ridge term are added only at fit time, once. They are not part of either subtracted data matrix. Public constructors and merge preserve the relationship between the private row ledger and the matrices; arbitrary private matrix injection is used only to exercise defensive rejection controls.

The new controls use real `SharedEncoderOwnerV1` output to construct `SharedFeatureBatchV1`. For each objective, every one of the 14 nonempty proper subsets of a four-row fixture is removed, and the result is compared against complete reconstruction from the remaining original rows. Comparisons cover the whole statistics object, digest, fit artifact bytes, row count and integer gap certificate. Only elapsed-time metadata is normalized. The action-only artifact comparison also checks preservation of value, uncertainty and threshold heads.

These are controlled fixture labels and finite implementation controls. They are not user trajectories, unseen task evaluation, a throughput benchmark, or evidence of a foundation model.

## Native execution and budget

The successful native job was `1a239c4f1a8-e37d-2379`. Its authoritative final status is `succeeded`, exit 0, with no timeout/cancellation and complete, durable output. `ROOT_SHELL_FALLBACK_EXECUTION.json` records the exact launch and final status. Inner command logs are in the exported archive even though the outer systemd wrapper had no stdout/stderr payload.

The exact expanded input script is `native-invocation-v4.py`: 103126 bytes, SHA256 `ada08fcb894978216010e6bc2381cf96e54831722bae31b290dd0e9ceb78ca1c`. The V4 input packet is 70863 bytes, SHA256 `d889112bd7d5a2db2341d34340b12de5a31751d2ce04279afa6c67cefcf53e20`.

The process was restricted to 100% of one CPU, 4 GiB memory and 600 seconds by a user systemd unit, with a 630-second outer limit. Rust used direct toolchain 1.96.0, `CARGO_BUILD_JOBS=2`, `CARGO_INCREMENTAL=0`, `CARGO_PROFILE_DEV_DEBUG=0`; tests used two threads. Native source: `/home/qian-qi/hepta-neuron-subtraction-48de-v1-source`. Reused target: `/home/qian-qi/hepta-circuit-recovery-17dd-target`.

The required sequential commands were:

```sh
just fmt
just test -p codex-hepta-neuron --offline --test-threads 2
just fix -p codex-hepta-neuron --offline
just fmt
git diff --check
```

The test phase took 32.257 seconds including compilation; actual nextest execution was 12.086 seconds. The scoped fix phase took 31.449 seconds, initial formatting 0.490 seconds and final formatting 0.406 seconds. There is no multi-hour training workload in this qualification.

The input, pre-test and post-test 129-file inventories were identical. After the tests, Clippy changed exactly one test-local statement from `let mut corrupted = total.clone();` to `let mut corrupted = total;` in the final overflow-control block of `cell_head_action_only_subtraction_tests.rs`. It did not change production code or assertions. The final code commit contains that cleanup. In accordance with the repository workflow, tests were not rerun after the scoped fix and final formatting; this qualification records that distinction explicitly.

## Preserved failure and correction history

| Stage | Observed outcome | Resolution and scope |
|---|---|---|
| V1 preparation, `1a239b088fc-e37d-22bb` | Ordinary baseline commit could not read an inherited, unrelated environment blob `ae0bd24ca843764361d8fa2e52be1475dadf77c9` | No patch/format/build/test ran. The next preparation retained inherited references with `write-tree --missing-ok` and `commit-tree`; all Neuron source bytes were independently pinned. This is not a claim that all unrelated repository objects were present. |
| V2 preparation, `1a239b2e073-e37d-22ca` | Comparing rendered patch text failed | All 32 differences were abbreviated `index` display strings (10 versus 9 hex digits); the other 6045 diff lines were identical. Replaced that insufficient display comparison with exact complete path/mode/full-blob/SHA checks. No build/test ran. |
| V3 native compile, `1a239bbd55e-e37d-231d` | Compilation failed with E0659 at 30 new test assertions | The two child test modules inherited an ambiguous assertion macro through a glob import. Added explicit `use pretty_assertions::assert_eq;` in both modules. Compilation took 40.991 seconds; no tests executed. The failure archive is retained. |
| Original V4 `process_start`, `1a239bf4ba7-e37d-2340` | `launch_unknown`; exact-key reconciliation did not retry launch | Both exact service units and job/evidence directories were absent, host health succeeded, and source files still had the pre-fix hashes. The root agent established that this invocation did not start before using a different launch entry point with the exact same frozen input. |
| V4 confirmed-unlaunched shell fallback, `1a239c4f1a8-e37d-2379` | All 328 native tests and the required fix/fmt gates passed | No second native job was started after this success. |

`V4_LAUNCH_UNKNOWN.json`, `V4_RECONCILIATION.json`, `PREPARATION_V2_DIAGNOSIS.json` and `NATIVE_V3_FAILURE_DIAGNOSIS.json` retain the detailed evidence. Failure archives are not replaced by the successful archive.

| Archive | Bytes | SHA256 | Verified manifest entries |
|---|---:|---|---:|
| `native-preparation-failure-v1.tar.gz` | 366964 | `54229e05b429fd69eca797bafc0f0b873635f407a89dd1021c2b28fe7dd5b31a` | 141 |
| `native-preparation-failure-v2.tar.gz` | 410641 | `fdd1e4813e3eed980b315fc609b8f5e44aed572f77e9ee50a6bf76a66677c12d` | 137 |
| `native-compile-failure-v3.tar.gz` | 416643 | `14e6d88d47a443adf00641ebd050591d48f45cbf662b0e679ffd643016033ed8` | 165 |
| `native-qualified-v4.tar.gz` | 427253 | `220e485abecb61fb64048faf967f3c8eac05057b7fde8aa7f82f0bfea2b33448` | 165 |

Every exported manifest entry has been checked for length and SHA256. The successful archive contains the final `.rs` source snapshots, all phase logs, full candidate patch, receipts and source inventories.

## Remaining product boundary

The fixed-pin call-chain review is in `OWNER_PATH.md`. Subtraction is not source authentication, a consent ledger, durable training-row admission, deduplication across process restarts, or revocation of published model uses. Clones of the old statistics can still exist. The current dense learner still fits its supplied whole training batch rather than consuming these cumulative moments.

New main `494689d10dde0883f9140b9ed6c42f1c97833fac` has a different source tree: it includes newer inference bindings and a Memory Cell backend, while the audited Cell journal/dense learner/moments modules belong to the candidate line. Its capabilities and integration compatibility require their own exact-source review. The e82 native result is not relabeled as a main-branch or whole-system qualification.
