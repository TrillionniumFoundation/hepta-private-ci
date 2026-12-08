# Temporal log-complement v2: execution handoff

This is an isolated, newly identified candidate. It has not inherited any old scientific qualification or trained endpoint. The unchanged original 52 component tests plus four new kernel/model integration tests and all four complete ancestor qualifications must pass before any formal training.

## Fixed identities

| Item | SHA-256 |
| --- | --- |
| Executing `source/TEMPORAL_SOURCE_MANIFEST_V2.json` | `88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433` |
| Canonical protocol payload | `2fc732f3f0f2fe08a10a7a1aa7ca325eb0c5172d877a3f84adcc3f3d812a5468` |
| Protocol file bytes | `3baa69643c5f340f2dcf9c13779b2748d77fc4a8c318a349933af357b605182b` |
| Exact 18-field Kaggle numerical environment | `7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d` |
| Imported qualified kernel file | `2c66c672ca9713374d89b55c4035adb8fc5a465038c7ea14cc427a02be99fbc6` |

The source manifest declares 66 members; the manifest itself is the additional file. It retains the old manifest files, records exactly eight explicitly amended files, and adds three modules. All original 52 test files are byte-exact. `CANDIDATE_DIFF.patch` and `STATIC_DESIGN_REVIEW.json` expose the complete changes and the frozen design comparison. The ancestor weights, data namespaces, mask and source orders, particle ownership, all 24 run IDs, optimizer and objective are unchanged. The source, execution, protocol and receipts use new identities.

## CLI

All paths below must be absolute after extraction. `TEMPORAL_V2_ROOT` and `TEMPORAL_V2_OUTPUT` are task-specific placeholders. The output directory must not already exist and must be outside the immutable source tree. `python -B` or `PYTHONDONTWRITEBYTECODE=1` prevents unsealed `__pycache__` files appearing in source. Set `PYTHONPATH` to the extracted `source` directory. The module below is intentionally still named `temporal_fitting_run_v1`: its candidate bytes and receipt schema carry the new version.

```bash
PYTHONPATH="$TEMPORAL_V2_ROOT/source" python -B -m experiments.multimodal_output_portfolio.joint_hepta_20261029.temporal_fitting_run_v1 \
  --mode qualification-tests \
  --source-manifest "$TEMPORAL_V2_ROOT/source/TEMPORAL_SOURCE_MANIFEST_V2.json" \
  --source-sha256 88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433 \
  --inputs "$TEMPORAL_V2_ROOT/inputs" \
  --protocol "$TEMPORAL_V2_ROOT/TEMPORAL_PROTOCOL_V2.json" \
  --output "$TEMPORAL_V2_OUTPUT/component-tests"
```

Run four independent ancestor shards with the same common arguments and `--mode qualification-ancestor --ancestor-index N`. The exact index order is:

| Index | Ancestor |
| --- | --- |
| 0 | `hepta-17-32` |
| 1 | `ordinary-17-32` |
| 2 | `hepta-29-32` |
| 3 | `ordinary-29-32` |

Each ancestor may use `--ancestor-root /absolute/pinned-ancestor-directory`; otherwise it downloads the original pinned public checkpoint using the unchanged loader. Direct downloading requires the cloud task's permitted internet option. A path supplied to `--ancestor-root` is still checked against the original ancestor manifest and import contract.

Each scientific CLI process sets one Torch compute thread, one interop thread, and deterministic algorithms, then rejects any difference in the complete 18-field registered numerical environment. The three prequalified Kaggle accounts may host independent tasks if all 18 fields match. A continuation of the same run must also match. Colab and ROG are not scientific execution substitutes in this study.

## What the five qualification shards must retain

The component shard must report all 56 tests, no skipped tests, and the original 88 actual media files. Four added tests cover the captured scalar failure, byte-exact ordinary-domain old/new arithmetic, live generator routing and inference/training path parity, and unchanged rejection of unsupported tails/innovation gradients.

Each ancestor shard performs the known failed TRAIN case with the actual complete K=4 joint-kernel objective and `torch.autograd.grad` over all trainable generator parameters. It does not call an optimizer for that diagnostic. It retains all gradients, including `None`, verifies finite values and at least one nonzero gradient, keeps frozen heads unchanged, and separately replays all four paths to check transition, latent, output and RNG equality. It writes and reads 16 actual media files. For `hepta-17-32`, the diagnostic must enter the formerly rejected rare-complement domain.

The diagnostic explicitly declares `original_failed_train_case_regression=true`, `original_train_data_read=true`, `TEST_opened=false`, and `optimizer_updates=0`. It is not a claim of fresh TRAIN independence or a proof that every parameter-gradient estimator is unbiased.

After that diagnostic, each ancestor runs both original qualification cohorts: one complete 15-mask, four-particle H1 update and one H3 update, complete initial/nonempty-Adam checkpoint restores, and their actual 15-mask evaluation populations. These use the separate original qualification namespace. There are two qualification optimizer updates per ancestor; the known-failure diagnostic has none.

Across the five shards, the expected actual media count is 2,072: 88 component files, 1,920 normal ancestor evaluation files, and 64 known-failure diagnostic files. The added regression has 16 objective paths and 16 independently replayed paths, respectively 48 and 48 core transitions. Retain every scientific file and every failure, not only summary JSON or selected samples.

## Qualification collection

After all five complete directories are retained, create a JSON document with this structure. `result_sha256` is the SHA-256 of the referenced terminal receipt's actual file bytes. The four ancestor entries must remain in the index order above.

```json
{
  "schema": "hepta.temporal-proper-kernel-study.log-complement.v2.qualification-collection",
  "source_manifest_sha256": "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433",
  "protocol_sha256": "2fc732f3f0f2fe08a10a7a1aa7ca325eb0c5172d877a3f84adcc3f3d812a5468",
  "tests": {"directory": "/absolute/component-tests", "result_sha256": "SHA256_OF_TESTS_JSON"},
  "ancestors": [
    {"ancestor": "hepta-17-32", "directory": "/absolute/ancestor-0", "result_sha256": "SHA256_OF_ANCESTOR_JSON"},
    {"ancestor": "ordinary-17-32", "directory": "/absolute/ancestor-1", "result_sha256": "SHA256_OF_ANCESTOR_JSON"},
    {"ancestor": "hepta-29-32", "directory": "/absolute/ancestor-2", "result_sha256": "SHA256_OF_ANCESTOR_JSON"},
    {"ancestor": "ordinary-29-32", "directory": "/absolute/ancestor-3", "result_sha256": "SHA256_OF_ANCESTOR_JSON"}
  ]
}
```

Use the common CLI arguments plus `--mode qualification-collect --collection /absolute/collection.json --collection-sha256 ACTUAL_SHA256`. This collector may run on a different environment because it only reads and validates complete retained artifacts; it must not execute a generator or optimizer. Its output `QUALIFIED.json` is the new qualification pin required by every formal task. Full archive attestation and original receipt checks remain necessary; a cloud process success status alone is insufficient.

## Formal cohort after qualification

Run every entry of the frozen protocol's `runs` list, using its zero-based list position as `--run-index`. Use the common CLI arguments plus:

```text
--mode train
--qualification /absolute/QUALIFIED.json
--qualification-sha256 ACTUAL_NEW_QUALIFIED_FILE_SHA256
--run-index N
--start-update START
--stop-update STOP
```

No chunk may exceed 24 updates. H1-U24 and H3-U24 each have one 0→24 chunk. H1-U72 has 0→24, 24→48, and 48→72. This yields 40 logical chunks, 24 complete independent runs, and 960 formal optimizer updates. Every noninitial chunk additionally requires:

```text
--predecessor /absolute/previous-complete-chunk/CHUNK.json
--predecessor-sha256 ACTUAL_PREDECESSOR_RECEIPT_FILE_SHA256
--resume-checkpoint /absolute/previous-complete-chunk/CHECKPOINT-START.pt
```

The complete checkpoint carries model, Adam, execution flags/buffers and scientific history. The predecessor's last complete checkpoint and all bindings must agree. Preserve the entire predecessor tree for independent collection. Cross-job transport must use official task-owned inputs with complete byte attestation: either the private input-manifest facility or the same-account `--kernel-source` facility loading prior task outputs. Either route requires an actual successful transport probe before formal use. Do not copy artifacts into a fabricated cloud success receipt.

Several independent logical tasks may be grouped sequentially inside a provider job only if their identities, exact environments, complete receipts, archives and failures remain separate and each scientific output is independently retained. Successive chunks of the same run may also share a provider job: each next chunk must perform the full completed-predecessor admission, and any failed or partial chunk stops that run chain. H1-U24 and H1-U72 remain distinct runs with independent original initialization; grouping must not reuse the former's checkpoint as the latter's first 24 updates. Provider wall-time and artifact limits remain operational constraints; they do not permit a changed sample population. A failed prefix cannot be continued as if it were complete.

The 23 old successful endpoints are historical evidence only. They cannot be imported into this new 24-run cohort. The original failed run and its checkpoint remain preserved. The complete original H1 first-24-update pairing must hold in the newly qualified environment.

Do not open the new temporal TEST until all 24 final endpoints and four original initial models have passed complete registry admission. The fixed evaluation has 224 logical shards, 13,440 conditional tasks, 53,760 actual four-modal bundles, and 215,040 actual media files. No checkpoint selection or tuning from TEST is permitted. A changed numerical candidate needs a new source manifest/protocol and its own full qualification; preserve earlier failed identities.

## Interpretation

This study tests fixed-schedule, distributional proper-score fitting of a real sampled Hepta multimodal generator. Passing the regression closes a demonstrated numerical rejection for one captured TRAIN case; it does not establish a general all-tail numerical certificate. Complete study improvements would be fitting and temporal-horizon evidence. They would not by themselves establish dynamic NDU portfolio training, continuous-time modality allocation, or superiority over a compute-matched optimal feedback baseline.
