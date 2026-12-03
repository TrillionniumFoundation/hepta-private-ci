# D6: complete eight-package native qualification failed

## Result and exact scope

The single original Linux qualification is [run 46773983623](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46773983623), attempt 1, job 143094526128. It used qualifier `56a97cb539a7d3d8ddc271b6de402f20210c7657`, product `d83a9b0b17ac34461506d1a9be552932e09f1033`, and formatter base `6d9b4a0b8befbb2a09d0377b0fc9744534a09125`. The job completed with failure at 2026-12-02 00:20:01 UTC.

The full original eight packages ran 1,285 active cases: **1,284 passed, one failed, and 19 frozen identities were ignored**. The actual inventory contains 1,304 cases in 45 suites. Of the 35 required cases, 34 passed and the same failed case did not. The complete inference core ran 55 passing cases and retained its one existing ignored measurement; its added missing-terminal-usage assertion passed.

The failed case is `native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone`, in `codex-hepta-infer-worker-host`. Its original JUnit records exit 101 and `Error: "missing actual thread/read terminal correlation"`, at 00:19:10.606 UTC with a recorded duration of 0.621 seconds. The whole-package summary records 124.054 seconds. The original package command returned 100.

All four explicit privileged parents, `just fix`, and final `just fmt` were **not reached**. No successful final qualification or parent report was manufactured. This run does not close the live Worker → separate owner → cold Memory chain, authorize Replay/training/payment, or establish that the ten recovery histories all executed.

| Package                       | Passed | Failed | Ignored |
| ----------------------------- | -----: | -----: | ------: |
| codex-hepta-agentd            |    294 |      0 |      11 |
| codex-hepta-infer-core        |     55 |      0 |       1 |
| codex-hepta-infer-worker-host |    113 |      1 |       0 |
| codex-hepta-memory            |    282 |      0 |       7 |
| codex-hepta-neuron            |    244 |      0 |       0 |
| codex-http-client             |     93 |      0 |       0 |
| codex-skills-extension        |    175 |      0 |       0 |
| codex-utils-pty               |     28 |      0 |       0 |

## Original artifact and first readback

`ORIGINAL.zip` is artifact 15556255549: 3,333,392 bytes, SHA-256 `a3343dd8ad7119bb9d82afa8c5358f8d265c5dfc59fd783cb939795f7a4ac94a`, Git blob `558eecea1c41ad156199ad2083958b03d7e798bb`. It retains all 635 original members, including its 631-file manifest and the three outside-prefix control logs.

The first local readback actually exited zero at 00:31:08.812487 UTC. It checked all manifest bytes, all 596 retained source files against the actual complete 12,788-entry Git tree, all 118 pins, exact inventory/JUnit identities, 19 ignored identities, 35 required results, and all 51 frozen executable identities after native failure. Five production executable identities changed between the initial build and the complete inventory build; freezing occurred after inventory, and all 51 then remained unchanged after the failed native command. Only the 510,480-byte issuer ELF is retained as executable bytes; the other 50 entries provide observed paths, sizes and hashes.

The complete original `READBACK.json` was saved locally before an executor outage, but its raw body is **not yet remotely preserved**. Its recorded identity is 21,685 bytes, SHA-256 `9e61c6e0bd3c22c573441e621830e4812e6cbdeeeb7d117646dc14c0b121b7cd`, Git blob `db4fbee59a5da4799217c94d1ae1230aba9efcfb`. `READBACK_STATUS.json.gz` is an explicitly new status record, not that missing raw body. The original successful reader execution receipt is preserved in `CUSTODY_EXECUTION.json.gz`.

## Byte recovery after the executor outage

The original ZIP was first downloaded and verified locally. After the outage, a separately authorized single byte-recovery operation copied the same fixed artifact to a new private Mac directory. It did not execute archived code, rerun the artifact reader, or launch native/model work. Job `1a2343174ca-50d7-efe` exited zero. Its 68 transferred chunks shared one version; each chunk, the complete SHA-256, and the Git blob identity were verified. The original ZIP was then uploaded to Git once.

The reader source was restored from the exact previously submitted patch and matched its original 22,126-byte size, SHA-256 and Git blob before upload. The original Git API response was recovered from the same fixed tree with exact original bytes. Static source expectations were reconstructed from those Git records and the already-bound ZIP central directory names and matched the original SHA-256. None of those restorations substitutes a new native attempt or changes the original failure.

## Containers and independent verification

`CONTAINERS.json` records every compressed container and decoded identity. Historical log, metadata and receipt bytes remain unchanged inside their containers. `FULL_GIT_API.json.xz` uses standard XZ so the complete original API response remains below the existing 512,000-byte file limit; only the original ZIP receives one exact-path exception. The policy starts from `8ab8f50ba2bb59d20cc086e136106ebcd73558da` and preserves the D5 exception and every existing rule.

To perform a future independent readback, decode `FULL_JOB.log.gz` and `ARTIFACT_SOURCE_EXPECTATIONS.json.gz`, restore the two exact API records from `API_SNAPSHOTS.json.gz`, and decode the complete Git API XZ into a gzip containing those same JSON bytes. Then invoke the preserved reader with the evidence directory, a create-only **NEW_READBACK.json** output, and `--git-tree` pointing to that gzip. Such an invocation is a new independent readback and must be recorded separately; this container preparation did not execute it.

The source set is selected qualification evidence, not the full dependency closure. The command CPU and wall observations are engineering qualification costs, not billed training work or a speed claim. Source reasoning about recovery contracts is separate from the original retained failure text. Linux results do not establish another platform's qualification.
