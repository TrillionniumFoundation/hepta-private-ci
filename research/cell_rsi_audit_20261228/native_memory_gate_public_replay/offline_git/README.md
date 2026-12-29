# Offline Git materialization regression

The current reproduction entry is `tools/cells/native_memory_gate_public_replay_20261228/materialize_git_offline.py`. It closes a concrete transport-policy gap in the historical helper: ordinary Git object reads can trigger partial-clone lazy fetching, and replace refs can change the object bytes returned by a read. Merely invoking `rev-parse` and `cat-file` did not establish the old no-fetch claim.

The original helper, SOURCE_LOCK, restore/review code and original scientific `run_1/` remain byte-identical. The original README and publication manifest are retained in `history/README.original.md` and `history/PUBLIC_FILES.original.json`. Their Git blob identities are `e7f31e64433c78d456d56479928c4307675ed505` and `5a4e302a87bb1baaacce4a62828ba599d27882c2`. The current top-level README and manifest are new navigation/publication versions, not relabelled historical originals.

## Enforced read contract

Every Git subprocess gets an empty `GIT_ALLOW_PROTOCOL` allowlist, `GIT_NO_LAZY_FETCH=1`, `GIT_TERMINAL_PROMPT=0`, `protocol.allow=never`, and `--no-replace-objects`. The allowlist overrides inherited `GIT_ALLOW_PROTOCOL=file` and per-protocol `protocol.file.allow=always` configurations. Environment variables that redirect Git repository, worktree, index or object directories are removed so the declared repository and its own on-disk alternates determine the object store.

A missing commit/tree/blob is an error. The helper records the completed prefix and failing command, writes `passed:false`, and exits nonzero. It does not acquire missing objects, rewrite history, alter the scientific source lock, switch the caller's branch or issue trust authority. Existing output or receipt destinations are rejected.

The receipt declares the transport settings and the absence of explicit fetch commands. It explicitly says that network activity was not measured; there is no hardcoded `network_fetches=0` claim. These controls concern Git transports in the trusted local Git executable, not an operating-system network sandbox or a claim about arbitrary executables substituted on PATH.

## Actual nine checks

All nine checks passed on the configured ROG host. The complete child process took **0.439554 seconds**, excluding source preparation, authoring, connector latency and publication.

| Check | Actual observation |
| --- | --- |
| Inherited file allowlist | overwritten by an empty allowlist |
| Explicit `protocol.file.allow=always` | local positive control exit 0; guarded `ls-remote` exit 128 |
| Real missing blob in a temporary promisor repository | absent before; unguarded file-only lazy retrieval exit 0; subsequently readable offline |
| Same missing-blob scenario with the new reader | commit/path resolves; blob read exit 128; object remains absent |
| Compatibility control without `GIT_NO_LAZY_FETCH` | empty transport allowlist still rejects recovery, exit 128; object remains absent |
| Real replace-ref control | unguarded read returns the replacement; guarded read returns the original blob |
| Actual unchanged SOURCE_LOCK | 102 fixed published files materialized with 204 Git reads; all byte/Git identities match |
| Actual CLI on an empty repository | exit 1 and a false receipt with no completed files |
| Frozen source and original lock | unchanged after all checks |

All regression remotes are temporary `file://` paths. The local positive control proves that a lazy fetch can really occur; the corresponding negative checks exercise actual missing objects and an effective deny-all policy. They are ordinary synthetic Git transport fixtures, not evidence of scientific or native execution. The regression does not invoke the preserved old helper or change its historical output.

The successful new materialization is separate from the original 100,329-call saved-evidence replay. It copies published bytes only: **0 new native calls and 0 training steps**. It does not repeat the scientific review or produce new performance data.

## Source preparation is explicit

The available local checkout initially lacked the fixed `b5b702b3f2cde8a1ae232a6ad6e005fcca1e6286` commit object. Its failed local probe is preserved. Before the offline run, five original objects—one commit and four ancestor trees—were explicitly recovered from fixed GitHub Git-data responses into a task-owned object database. Every serialized Git object had to match its complete original object ID. The 102 commit/path resolutions were then checked. Existing immutable blobs and other available trees were read through a local alternate object database.

`source_preparation/EXPLICIT_GITHUB_OBJECT_RECOVERY.json` records this preparation and all 102 resolutions. The original response bundle is retained privately with its hash in the projection manifest. This preparation used the authorized GitHub connector; it is not counted as an offline acquisition, and it is not an implicit fetch by the new helper. The task did not reconstruct a complete historical repository or invent missing source bytes.

If a user's checkout lacks a fixed object, the current entry fails closed. The user must first obtain that exact object explicitly from an authorized source. The helper never silently falls back to a moving branch or network fetch.

## Reproduce or verify

With the unchanged SOURCE_LOCK objects already present, use the current README's two commands. For transport regression in a fresh external destination:

```bash
python3 -B tools/cells/native_memory_gate_public_replay_20261228/test_materialize_git_offline.py \
  --git-repository "$HEPTA_REPLAY_REPO" --output "$HEPTA_OFFLINE_TEST_OUTPUT"
```

The regression writes its pre-execution source freeze before any checks. It retains local fixture repositories and the materialized input copies in that destination. Those derivative copies are excluded from this publication because their identities are fixed and the source program reconstructs the fixture. The full command observations and both successful and rejected CLI receipts are published.

To check this publication without rerunning any command:

```bash
python3 -B research/cell_rsi_audit_20261228/native_memory_gate_public_replay/offline_git/verify.py
```

The verifier checks the current manifest, resolves the original README through its preserved historical copy, confirms all 38 original listed artifacts retain their identities, and binds the nine checks and 102-file result to the unchanged source lock. It verifies projected byte identities separately from original private receipt references. It does not claim to recover or independently rehash private preimages.

Account paths in new process observations are projected. `PROJECTION.json` records each original/public pair and a private raw archive hash. Historical source, original run receipts and science inputs are not projected again or rewritten.
