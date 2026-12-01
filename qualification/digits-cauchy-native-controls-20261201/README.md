# Integer Cauchy router: native implementation and control evidence

This package preserves the real implementation checks for #7741 and #7742. It contains **no new public-data model scores**. The separately frozen experiment driver is responsible for any later 56-candidate study; these controls must not be relabeled as that study.

## Frozen source and scope

| Component | Exact source |
| --- | --- |
| Original linear-router baseline | 6c268010bb34198b89723f32738c968ea856de3e |
| Integer encoder, #7741 | 21df11d336afc1ca441b0b84357bb96d08884639 |
| Complete native example, #7742 | aedf1534746862aa995b00f30dafd36a71a23d13 |
| Initial root-owned protocol | 6be73ea2ea440de16bab758b4f9a8bcb8880b2ed |

One representation is fixed before candidate scoring: 64 centers selected without labels from 160 training inputs, fixed digest/index tie order, and the lower median of all 2,016 center-pair squared distances. Features are floor(Q*S/(S+distance_squared)) with Q=2^24 and checked i128 intermediates. Only the native ridge head solver uses floating point.

The encoder artifact stores 64 center coordinates and a commitment to all 160 ordered training indices/input digests. Cold decoding verifies canonical bytes, numeric bounds, center identities and the median. Every fit separately rebuilds the unique artifact from the actual 160 training inputs and compares exact bytes; cold loading alone does not certify the FPS source. The driver binds its own immutable artifact digest, and the actual SharedEncoderOwner validates the returned feature artifact.

The example evaluates all three native heads and all three encoders on each prediction. Parent argmax remains over all ten actions. Only the router uses the new representation. Routing uses the fixed Q24 threshold comparison; evaluation labels enter the report only. The topology is authored. DENY_ALL is retained: no Replay permission, runtime route, adoption, reward, discovered topology or foundation-model claim follows from these checks.

## Actual runs

All executions used an isolated original workspace at ai395:/tmp/hepta-kernel-router-native-d965, with verified just 1.59.0 and cargo-nextest 0.9.152 binaries and Rust 1.96.0. The existing Cargo package cache was available; target output was isolated. Hosts were not dedicated benchmark machines.

| Stage | Actual job | Result | Wrapper wall seconds |
| --- | --- | --- | ---: |
| Workspace/source preparation | 1a22f15cfea-4d5a-26b | Exact base and tool pins prepared | 11.380952 |
| Initial encoder controls | 1a22f1bcbf2-4d5a-26f | Compile failed, exit101; no tests ran | 8.277493 |
| Corrected encoder controls | 1a22f1e7238-4d5a-273 | 3/3 standalone; 242/242 original+harness, zero skipped; fix/format completed | 12.534848 |
| Complete example | 1a22f24393f-4d5a-277 | 3/3 example; 239/239 original, zero skipped; release build and fix/format completed | 29.938685 |
| Expanded frozen rejection controls | 1a22f262463-4d5a-27a | 3/3 expanded example methods, zero skipped; fix/format completed | 6.478362 |

The initial compiler failure was real: Digest32 does not implement Serde. The correction uses [u8;32] only in the wire DTO and converts at typed boundaries; no core-type or dependency change was made. Its original source and full diagnostic remain in the archive.

The three example methods are repeated across source epochs; the table does not represent nine distinct new tests. Stage one temporarily included the same three methods in an integration harness, giving 239+3=242. Stage two removes that harness, so the original crate returns to 239 and the explicit example command runs the three methods separately.

The test-only follow-up added the already frozen width/domain/profile/center-binding negative assertions. It did not rerun the unchanged original crate. Its malformed requests have valid recomputed input digests and lie inside the generic owner's bounds, so the new kernel driver performs those refusals. The owner has no request-id deduplication.

The complete-example sequence includes a 10.284359 s source fetch and 12.139996 s release build (22.624091 s child CPU). The pre-tool release executable was 4,279,024 bytes, SHA-256 db76bd6b6e6400334a7ac6f50a93108f177dfcd8bd3e9833491d0d4fc4d5f636. It was built but never run on a public dataset during these stages. The ELF itself is not duplicated in this lightweight package; its exact source, build command and hash are retained.

Tests precede scoped fix and explicit-base format in every successful source-change epoch, as required by the repository. The published source is exact tool output. No post-format manual execution is claimed. A later checkout/CI execution of a published commit is a distinct run.

## Native commands and cost contract

```text
digits_kernel_router prepare TRAIN OUT
digits_kernel_router fit TRAIN ENCODER OUT RIDGE
digits_kernel_router predict DATA PARENT CHILD ROUTER ENCODER VARIANT THRESHOLD INTERVENTION OUT
```

The stable negative reasons are `kernel canonical profile` for appended whitespace and `kernel router encoder identity` for a different valid encoder supplied to the fixed head. The execution driver must require exit1, the specified native reason and no RESULT.json.

Actual loops count 645,120 preparation/reconstruction squared-distance terms, 129,024 per cold median verification, and 4,096 distance terms plus 64 divisions for each kernel forward. The 64x64 i64 centers occupy 32,768 scalar bytes. These are arithmetic/payload components, not total CPU or peak RSS; subprocess records include parsing, hashing, copies and tool/setup costs.

The final explicit commands are:

```sh
just test --locked -p codex-hepta-neuron --example digits_kernel_router --retries 0
just test --locked -p codex-hepta-neuron --retries 0
```

They are followed by the scoped fix/format sequence recorded in each actual wrapper. This package introduces no alternative test wrapper or replacement workspace.

## Recover and verify all raw evidence

```sh
python3 recover_verify.py /tmp/hepta-cauchy-controls-recovered
```

The verifier reconstructs the archive from four ordered Base64 parts, checks its fixed SHA-256 and size, verifies all 75 members against 74 manifest entries, rejects unsafe/duplicate members, checks the original failure and five actual success summaries, validates pre-tool/published source identities, and checks test/fix/format ordering. It writes the recovered ZIP and READBACK.json. It does not run a model or rerun tests.

Archive: **139,478 bytes**, SHA-256 **c1ad336bda92ba47fbc4472817adbac328053353f264d25e87d086459386c936**. Its 75 files expand to 462,750 bytes and contain the original result/log/source epochs, all wrappers, tool/source pins, final source and independent captured-byte comparisons. No dataset or model weights are included.

The verifier itself was actually executed in job 1a22f313aba-4d5a-291: exit0, 0.064128 s wrapper wall / 0.031809 s child CPU; inner verification 0.004026 s. Its source SHA-256 is 705f18e9b1ec5339080503d606403d689331bac5c011c464d4e86b2e5740e204. Separately, V8 recomputed all 19 previously captured file byte lengths/hashes, all four Base64-part hashes and the complete reconstructed archive hash, with exact agreement.

Packaging had its own preserved failure: the first connector response was unavailable, and exact same-key reconciliation later recovered job 1a22f2c42fd-4d5a-27d with reused=true and exit1 because rg was absent from that process PATH. A known failed packaging task was corrected by listing only the same four evidence directories with Python. Job 1a22f2dcb66-4d5a-282 then built and read back the archive successfully in 0.011391 s. No training/test execution was replayed or inferred from a timeout.

## What remains outside this evidence

These results establish a bounded, canonical native representation and its real integration path. They do not establish better development performance, independent final generalization, reduced end-to-end training time, or autonomous neural organization. All public-data performance decisions remain in the separately frozen experiment and its complete raw receipts. The separate UCI final was not read or scored here.
