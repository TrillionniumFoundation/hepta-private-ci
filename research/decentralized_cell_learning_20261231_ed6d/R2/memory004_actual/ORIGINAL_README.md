# Memory004: original RunStart → selected Memory Cell owner

This change installs an opt-in host resource on the existing authenticated RunStart and canonical neuron stage. The resource consumes the original verified model selection, revalidates the current registry, executes the actual HMCELL3 integer model through the existing Cell control contract, and records the resulting inference/cost/commit in the original Cell journal and witness lifecycle.

The new host resource is absent by default. It grants no serving, mutation or adoption authority. Receipts remain DENY_ALL. Its canonical neural output is a digest of the original witnessed Cell receipts and their numerical representation; this commit does **not** wire Memory logits into canonical Intuition utility scoring. The later effective-request, ordinary trace, history-input and source→score combination remains separate.

## Source and lifecycle boundary

The unique implementation base is `2448f2b538120938a0441955357dc4666dc6ae40`, the head of the dependency PR #8914 when this publication was prepared. The six original review stages A/B/C/D/E1/E2 were applied in order and the resulting 19 source files were checked byte for byte against the frozen candidate. Fresh runs cannot import another run's checkpoint. Explicit recovery uses the same original owner; uncertain pending work is retained and cannot silently become NoUpdate, zero cost, fallback or repeated dispatch.

Binding covers the original RunStart record, model selection, complete ordered Cell table, runtime and encoder, legal support, source bytes/frontier and clock epoch. Checks occur before encoding and immediately around actual dispatch. Per-cell retry uses the committed original operation, so another partition advancing the shared journal head does not change the old operation's stable receipt.

The final publication contains 20 source paths. The additional path is the original scoped Clippy's two equivalent `PoisonError::into_inner` method-reference substitutions in `compaction_checkpoint_host.rs`. All final source bytes and the full tested-to-final mechanical delta are preserved here.

## Actual qualification

| Gate | Actual outcome | Command wall time |
| --- | --- | ---: |
| Original `just bazel-lock-update` | Exit 0; genuine generation; both lock files unchanged | 442.368 s |
| Source-built CLI continuation 002 | Exit 0; pinned binary below | 257.165 s |
| `just test --locked -p codex-hepta-neuron -p codex-hepta-agentd` | **772 passed, 6 original skips, 30 binaries** | 1003.908 s |
| `just fix --locked -p codex-hepta-neuron -p codex-hepta-agentd` | Exit 0; 7 mechanical suggestions in 3 files | 427.794 s |
| `just fmt` | Exit 0 | 0.665 s |

The test command used the complete default targets and features of both affected packages: no `--lib` restriction, test-name selection or reduced feature set. The 10 new Memory-control/run methods are included in 772, not added again. The Cargo build reported 14m23s and nextest reported 136.754s of test execution.

The source-built CLI is 1,445,668,512 bytes, SHA256 `1b084a36707e2d3ffae549c4a07a991ef3ba19d55813fb9057ef4e4305ce6583`. The fixed toolchain is Rust 1.96.0. All gates used the real full project context on pocket4 with an independent target and the original wrappers.

The original repository instructions require test → fix → fmt and explicitly prohibit retesting after fix/fmt. The final formatter/Clippy diff was read and is included as `POST_TEST_FIX_FMT.patch`; **772 applies to the original tested source, not an invented post-format run**. No Bazel compile_data build was run; successful genuine lock generation is recorded separately from Cargo compilation and tests.

## Preserved unsuccessful or uncertain observations

The first source-preparation command returned exit 1 after all 19 byte identities matched: a subsequent whitespace check rejected the candidate's trailing blank EOF lines. This was not a Rust compilation failure.

CLI prerequisite 001 has no authoritative terminal outcome after a host reboot. Its original 62,573-byte stderr, including 890 NUL bytes, is preserved in the raw archive and the JSON evidence bundle. The new boot, absent old unit, absence of observed owned native processes and absent CLI justified an explicit same-source continuation 002. The old record remains UNKNOWN; no exit code, OOM attribution or reboot cause is fabricated.

The 4 GiB cgroup cap was heavily exercised. CLI002 reported 13,026 max events and a 4,294,967,296-byte peak; the project tests reported 122,215 max events and a 4,294,983,680-byte peak (16 KiB above the configured cap), with zero recorded OOM events. These observations are preserved, not rounded into a claim that the workload had abundant memory. CPU values are owned-cgroup snapshots including wrapper/descendant work through sampling, not complete request attribution.

## What this qualification establishes

The fixture suite checks the original typed selection, real model execution, original journal/witness commits, exact retry, changed-source/legal-support rejection, missing or revoked registry rejection, partial pending work, deadlines/clock epochs and the actual canonical runner's neuron-stage call. It establishes this finite implementation path in the qualified local project.

It does not establish real-user trajectory quality, learned scorer adoption, net useful-work reward, online optimizer performance, automatic model training, production deployment, compatibility with later main, or a complete MCP→training loop. Dedicated scientific/training jobs in this task were zero; functional fixtures do execute model code and their call count was not separately instrumented.

## Evidence and durable originals

- `SOURCE_MANIFEST.json`: final 20 path identities, with tested preimages.
- `FINAL_SOURCES.json`: complete final source bytes.
- `FINAL_SOURCE.patch`: full implementation delta from 2448.
- `POST_TEST_FIX_FMT.patch`: exact mechanical delta after the original test.
- `QUALIFICATION.json`: actual gate counts and scope.
- `original/`: immutable preparation, Bazel, interrupted CLI, continuation CLI, complete test and postprocessing receipts, commands and logs.
- `RESOURCE_RELEASE.json`: terminal units and owned-process scan, retaining unreadable/vanished process entries as unknown.
- `EXPORT_RECEIPT.json` and `TRANSFER_RECEIPT_001.json`: complete original archive identities and the independently checked Mac copy.

The archive `MEMORY004_FULL_ORIGINALS.tar.gz` contains 293 files (30,018,230 uncompressed bytes): **4,735,192 bytes**, SHA256 **`0211840d0fd22920e204d951d7d52739d64360158c0993ae8bfa6054fd82275e`**. Durable original: `/home/alex/work/hepta-memory004-native-ed6d/final-evidence-001/MEMORY004_FULL_ORIGINALS.tar.gz` on pocket4. Verified additional copy: `/Users/qianqi/hepta-memory004-native-ed6d/MEMORY004_FULL_ORIGINALS.tar.gz` on mac. The archive is external to Git; its exact identity and all essential qualification logs are retained in this commit. Any later Library receipt is separate and must identify these same bytes.

Source changes are intentionally reviewable as the original six stages; this commit publishes their coherent tested composition and final mechanical formatting. Later source→score changes need their own exact merged source and complete affected-project qualification.
