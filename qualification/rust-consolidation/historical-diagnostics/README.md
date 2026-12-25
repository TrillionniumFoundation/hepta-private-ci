# Historical Rust consolidation diagnostics

This directory preserves six source-bound diagnostic experiments during Rust branch consolidation. Each source-SHA directory contains every file changed by that source commit, with its original bytes and mode. `manifest.json` records the source commit, merge base, original path, exact Git blob, relocated path, capabilities and current implementation witnesses.

The live SDK workflow at `96f69294a99c0a5b438b58c487b08bdf41336678` contains the useful cquery exit-status and repository-cache repair from both SDK source commits. Its current 360/180-minute timeout, Python SDK job, TypeScript build/lint/test/warmup steps and required gates remain intact. The historical SDK YAML remains here as the original experimental input, including its older timeout; it is not the live workflow.

## Preserved experiments

| Source | Distinct evidence or execution model |
| --- | --- |
| `15a6fe0d454d0dde1fdd995eb08908983ba9d7b9` | Exact pinned inventory tooling and frozen input, live branch inventory, bounded resources, complete or partial audit artifact. The actual inventory script and input remain unchanged in the current tree. |
| `2b2c7f0b9b010e3d0dceb04bf245efdcec520ee3` | Repaired a32 SDK on a sealed keyless toolchain, read-only policy observations and staged executable identity. Policy observations do not establish namespace capability or test success. |
| `9f1b330e90197d25e7524864d01129b28a0a3d44` | Repaired a32 SDK with an actual ordinary-user namespace probe and both Python and TypeScript SDK jobs. This capability experiment remains distinct from policy-only observation. |
| `90a3f642d7b66e2621da1a16c146a52c3c92b751` | Original parallel Wine suite followed by four isolated cases on one host, with process attribution and quiescence observations. |
| `5675d4bad5bcb3d47f11415ee518bfab9766f2cc` | Original Wine job followed by four fresh-job isolated cases; source, command, raw-log and sealed-artifact provenance control the diagnostic dependency graph. |
| `e1a4f619a5677d5cdc4f5307d1dc7cf1af61821e` | One original parallel Wine suite on an unchanged admitted host, pinned job-local tools and runtime identity checks. Focused cases are deliberately rejected. |

The SDK and Wine native harnesses enforce their historical a32 parent/tree, file allowlists and event/branch contexts. They are retained as historical experiments, not generalized main-branch runners. The inventory workflow likewise binds a specific earlier main/stage pair. Their YAML files live under this qualification directory and do not register active GitHub workflows. Generalizing a native experiment would require a separate source/context review; removing these guards would change its evidence contract.

## Contract validation

The original Wine contract suites were run against the exact preserved helper/test bytes: 44 tests for `90a3`, 97 for `5675`, and 119 for `e1a4`, all passing. They create synthetic Git, process, policy, log and tool fixtures. They neither execute native Wine tests nor install downloaded tools. Their full commands and log digests are recorded per source in `manifest.json`.

For example, from the repository root:

```sh
python3 -B qualification/rust-consolidation/historical-diagnostics/5675d4bad5bcb3d47f11415ee518bfab9766f2cc/.github/scripts/test_a32_wine_diagnostic.py -v
```

This preserves and exercises the historical harness contracts. It does not replace the repository's required checks, prove native SDK or Wine success, or establish that the source branches have been merged and retired.


## Additional source-bound diagnostics

- 7d321397fda8b06afda8f29d7ef71520995d5f12/ preserves the original native Exec authorized-read collector and its historical input manifest. Source and native capability guards remain intact.
- d4f5f05055a5094e090945d99900658d7b4370df/ preserves the complete later configured V8 closure-classifier change and exact formatter import. All four original classifier contract tests pass; they exercise label parsing only. This separate directory leaves the earlier archive unchanged.

Each additional directory has its own source/path/blob manifest and execution-scope notes. The original six-experiment manifest.json remains an immutable record of its earlier review.
