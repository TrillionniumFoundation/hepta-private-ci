# Native learned-gate public evidence replay

This stage closes the public restoration gap in the learned-gate evidence. It reconstructs a fresh review layout solely from fixed, already published Git objects and the original published PUBLIC_MANIFEST. It then checks all **100,329 saved native calls** using the independent rational and signed-byte logic copied from the preserved v1 reviewer.

No ELF is loaded, no new native invocation occurs, no model is trained, and no evaluation population is added. The previous native-gate stage, its original v1 independent review source, and its original review result remain unchanged.

## Actual result

The first public replay run passed on the configured ROG service using Python 3.14.4 (Linux x86_64).

| Check | Observed result |
| --- | --- |
| Fixed published Git files | 102, all byte counts, SHA256 and Git blob identities verified |
| Original public manifest | 50 logical files / 50 stored parts verified |
| Original bytes actually reconstructed | 46 unchanged logical files |
| Metadata projections | 4, with explicit public identity and declared original reference |
| Frozen original source/input/dependency identities | 52, checked before and after replay |
| Saved native gate engineering calls | 173, including 12 native domain rejections |
| Saved learned event gate calls | 50,072 |
| Saved memory calls | 50,084 |
| Total saved calls | 100,329 |
| Independently recomputed rational boxes | 3 |
| Saved episodes | 12, with actual gate return → MEM request → actual carry checked |
| Same old MEM request/return journals | All 3 profiles exactly match |
| Query payload correctness | 8/8 clean episodes; 2/4 marker corruption episodes |
| New native calls / training steps | 0 / 0 |

The corrupted-marker failures remain visible. This restoration stage does not change the model, head, event decisions, or earlier result.

The review proper took 0.310420 seconds. The complete run, including restoration, the expected old-reviewer failure, two negative controls and final identity checks, took 0.528652 seconds. Child-process wall measurements and the twelve original input-transfer receipts are retained separately; these timings do not include interactive authoring or connector latency.

- Run result: `run_1/RESULT.json`, SHA256 `f7f28fcc1fe967752df9f54034063b5efa8b95eb1df07d9da6467c222b6996a1`.
- Independent public review result: `run_1/REVIEW_RESULT.json`, SHA256 `931d9f47da1100f0f2db53a9701fd20cb8268ffb7ac5a45b8a7b481dc79efd64`.
- Original native result checked: SHA256 `34303d399bbe727798d64131abfb3b94787d13c68ed9188df0ad7a77e0eed2d3`.
- Fixed SOURCE_LOCK: SHA256 `8c6a080bc2b5cecc8f5256dd004b289c6f440cf1c08af3ffbcbd34ad2f1e5476`.

## What the four metadata identities mean

The old review compared BUILD_RECEIPT against its original raw SHA256. The public package deliberately projects process paths, so its public BUILD_RECEIPT has different bytes. Running the unmodified v1 reviewer against the fresh public layout actually failed with `ValueError: build binding`. Its source and original successful raw-layout RESULT are unchanged. The expected failure stderr and exit status are retained in `run_1/`.

The new reviewer keeps its ordinary `pin()` function unchanged. It hashes the actual public receipt and verifies that hash against the exact pinned manifest. It separately verifies that the original native execution report's receipt reference equals the manifest's declared original identity. It also checks the public receipt's five emitted artifact identities, four source/parameter identities, compiler identity declarations, and emitted artifact fields against the restored bytes and frozen protocol.

| Logical path | Public projection |
| --- | --- |
| `build_attempts/stage1/build/BUILD_RECEIPT.json` | repository checkout path, 3 occurrences |
| `build_attempts/stage1/process/PROCESS_RECEIPT.json` | repository checkout, compiler Python and compiler checkout paths |
| `qualification_1/execution_attempt_1/PROCESS_RECEIPT.json` | repository checkout, compiler Python and runtime workspace paths |
| `qualification_1/preparation_attempt_1/PROCESS_RECEIPT.json` | recovery repository and recovery Python paths |

For these four files, **the private original preimages are unavailable to this replay and are not reconstructed or independently rehashed**. The original identities are declarations bound to the pinned published manifest. They are never returned as the hash of the projected bytes. All other 46 logical files are checked against their unchanged original byte identities. The exact original/public pairs and category occurrence counts are retained in SOURCE_LOCK, RESTORE_RECEIPT and REVIEW_RESULT.

Two separate copies of the restored public layout were used for negative controls: appending a byte to the public build receipt, and replacing the original SHA declaration in the public manifest. Both were rejected at the corresponding byte-identity check. The altered files and explicit rejection receipts are published under `negative_controls/`; the original inputs remain unchanged.

## Reproduce from an authorized checkout

The source entry points are under `tools/cells/native_memory_gate_public_replay_20261228/`. SOURCE_LOCK fixes all 102 repository paths, complete commit IDs, Git blob IDs, byte counts and SHA256 values. It covers the native-gate publication, frozen model/source dependencies, original episode layout and the preserved v1 review source/result. No moving branch is an input.

Create an empty work directory outside the checkout, set `HEPTA_REPLAY_REPO` to the authorized checkout that contains those Git objects, and run:

```bash
python3 "$HEPTA_REPLAY_REPO/tools/cells/native_memory_gate_public_replay_20261228/materialize_git_offline.py" \
  --git-repository "$HEPTA_REPLAY_REPO" --output published --receipt git_materialization.json
python3 "$HEPTA_REPLAY_REPO/tools/cells/native_memory_gate_public_replay_20261228/run_public.py" \
  --published published --restored restored --output replay_run
```

The current `materialize_git_offline.py` entry uses only `git rev-parse` and `git cat-file` with `GIT_ALLOW_PROTOCOL` set to an empty deny-all allowlist, `GIT_NO_LAZY_FETCH=1`, `GIT_TERMINAL_PROMPT=0`, `protocol.allow=never`, and `--no-replace-objects`. A missing local object is an error; it does not trigger automatic source acquisition. Obtain any missing fixed objects explicitly through an authorized source before retrying. This Git transport policy is distinct from a packet-capture measurement.

The original `materialize_git.py` is preserved unchanged. Its unqualified no-fetch claim was not established by its syntax check: ordinary Git reads can lazily fetch in a partial clone, and its old `network_fetches=0` field was not measured. The original README and complete original publication manifest are preserved byte-for-byte in `offline_git/history/`; the current entry, real local-only transport controls, and exact historical bindings are documented in `offline_git/README.md`.

The original recorded scientific replay received its fixed Git files through the GitHub connector, then checked all 102 byte/Git identities on receipt. The receiver, twelve batch receipts and original `run_1/` remain unchanged. The new offline entry regression is a separate validation of materialization and failure handling; it does not change or rerun that recorded scientific replay.

The restore/replay entry points require absent destinations, reject symlinks and unexpected files, validate each stored part before concatenation/decompression, and verify all reconstructed public byte identities. No raw-layout fallback, production implementation import, function substitution, hash bypass, or private receipt retrieval is used.

## Publication boundaries

PUBLIC_FILES lists every new published file with byte count, SHA256 and Git blob identity; no blob exceeds 512,000 bytes. It does not republish the five-megabyte fixed input cache or the two full negative-control copies: their exact inputs are already published and reproducibly bound by SOURCE_LOCK. Only the two altered negative-control files are added.

New transport/process observations are explicit allowlist projections. Their saved decoded tool responses remain private and have recorded hashes; account paths and operational connection fields are omitted. This is separate from the four historical metadata projections discussed above.

The stage establishes reproducibility of the published saved-call evidence. It adds no general machine refinement proof, native training, full encoder/readout execution, ordinary Agentd lifecycle integration, or general RSI claim.
