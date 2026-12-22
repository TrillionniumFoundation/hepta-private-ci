# Fixed-snapshot incremental semantic coverage join

The fixed snapshot remains `22e9f7df460818ba9aaeadd0e08961ca1e81abda`, tree `092e11e2f82905aa9703c3b098e97b69be7d5b0f`. The previously qualified base contains 3,737 semantic-review path/blob pairs. Seven subsequent whole-source review batches add exactly 36 paths and 489,360 source bytes, giving **3,773 / 15,206 reviewed and 11,433 pending**. Within the complete fixed `codex-rs/core` tree, coverage moves from 315 / 704 to 351 / 704.

## Exact incremental accounting

Base ledger: `c92489bb71c1ae9c40fce53ad66daa318b17b8b3` (1,481,570 bytes).
Final ledger: `493bf74e6c8207d6788d7576447aab31ef972ae3` (1,510,348 bytes).
Bounded increment: `ba486b4e1529967e16c39fae22922006f7d897cc` (48,740 bytes).

The replay checks every inherited row remains identical and every added path is new. It binds complete source bodies, authored semantic reports, per-batch input maps, row arrays, source byte counts, fixed-tree membership, and cumulative counts. Applying only the declared increment to the base reproduces the final ledger **byte for byte**, including its original JSON serialization. Historical intermediate-ledger references are retained; this is a direct base-to-final join, not a claim to have re-read every intermediate ledger or re-audited all inherited sources.

The only metadata changes are the counts, the seven review batches, the explicit inherited-status explanation, and the previously delivered source-only MCP-FILE-ARRAY-01 proposal. That proposal remains marked unqualified/unapplied in this historical ledger. No claim is made about later current-main changes.

## Review batches

| Batch | New paths | Whole source bytes | Declared source test methods read |
|---|---:|---:|---:|
| Production dispatch | 8 | 157,482 | 34 |
| Executed-call recording | 4 | 37,209 | 6 |
| Input admission and upload bridge | 3 | 44,130 | 6 |
| MCP catalog and policy binding | 4 | 64,728 | 15 |
| Full MCP invocation implementation | 1 | 79,155 | 0 |
| Resource, hook and upload integration | 9 | 54,640 | 17 |
| Code-mode dispatch and wait | 7 | 52,016 | 6 |
| Total | 36 | 489,360 | 84 |

All 84 are declarations read in source; **zero native test methods** were executed in these review batches.

## Tree membership is reconstructed

Three complete ordinary-Git tree responses were freshly read and archived. The root and codex-rs shallow tree objects and all 49 core directory objects are reconstructed using actual Git object bytes and ordering. Their SHA identities match the fixed tree chain. The core recursive response comprises 752 entries: 704 blobs and 48 non-root directories. Thus new-row membership does not rest on `truncated:false` alone. This local tree proof does not recount unchanged repository subtrees or redefine the original 15,206 denominator, whose chain-derived provenance is preserved exactly.

## Collection, reading and execution remain distinct

The 298 official HIA compiler/support files (4,543,566 bytes) were collected for a separate official-source build. They belong to the separate Hepta repository and receive **zero** fixed hepta-private-ci coverage credit. Source collection alone, metadata-only inventory reads, already reviewed support such as response_adapter, and newly authored research code also receive zero new credit here.

The seven batches contain previously completed whole-source semantic readings with concrete role, dataflow, error, authorization and test-scope findings. The JS replay verifies their evidence and accounting; it cannot automate or certify the human reading itself. It also does not prove production correctness, native execution, model success, a full-repository audit, or current-main state.

## Material integration findings retained

Actual production routing connects typed tool requests to the real runtime with provenance, cancellation and ordinary inner-action approval; code-mode status is control status, not scientific success. MCP resource wrappers produce bounded content and leave resource authorization to the actual runtime/server boundary; this observation is not an access-bypass claim. The file-array proposal concerns early upload side effects before a later non-string element is rejected; the new source review does not upload private files or execute that regression. Resource and code-mode transport support is not evidence of encoder, shared-theta training, decoder quality, NDU optimization or HIA execution.

The actual current research encoder remains the separately qualified native audio/vision/video execution source; this batch does not replace it with the older text-serialization history.

## Reproduction and publication boundary

Checker `5b0c177ca8b9fbc1cc3140c7aec5803744afbacb` completed **14,586 identity/accounting checks** and reconstructed 51 Git tree objects. Whole result `269fc3d803f0314541b0a55d1bccf0538b90d8ba` is 24,578 bytes. Input map `fb32c0d373e94bb351d6193b45db09fd79499e45` identifies all 63 complete UTF-8 bodies and the exact integrity helper.

No H, native interpreter/compiler/model, provider allocation, Git ref mutation, deployment or installation was performed by this review. New JS source remains subject to the repository's normal formatting/publication workflow; the replay is not a formatter qualification.
