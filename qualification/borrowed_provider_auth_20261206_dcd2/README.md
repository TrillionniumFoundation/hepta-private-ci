# Explicit provider-store borrowing for an isolated Agentd

## Result and scope

The candidate adds an explicit operator-created `BorrowedProviderAuthStore` to AppServer and the opt-in Agentd flag `--borrowed-provider-auth-store ABSOLUTE_EXISTING_HOME`. Default behavior remains `None`. Agentd's private runtime home, SQLite location, Fleet identity and initialize handshake continue to use its registered home.

Six distinct new auth unit groups and both actual Fleet/Supervisor/Agentd/native-driver integration scenarios passed on the native Linux runner. The six groups were established as five passes in attempt 02 and the corrected remaining fixture in attempt 03. They were not reported as a single all-green six-test invocation. Both integration scenarios ran in attempt 03, with one local mock-provider POST each. The integration suite uses synthetic ChatGPT tokens and test-only inference authority; it is not a human turn, production learning admission, or proof of useful work.

AppServer and Agentd scoped `just fix` and final `just fmt` completed. An intermediate scope guard correctly failed after AppServer Clippy touched a pre-existing test file. All unrelated automatic changes were archived and restored. The only retained post-test change removes a redundant reference in the new integration test. Product implementation bytes match the tested bytes.

## Identity and reconstruction

- Product parent: `347c9bcb9231fe3c4d4fe6bf6a881cc5300c90b3` (critical-lifecycle decoder stage).
- Native local projection: `89b3b1ce20816c0840cad202e9736e4f165b30eb`; this is an honest local projection commit, **not** the upstream commit.
- Materialization verified 11,441 baseline files with zero mismatches, then installed only the 13 declared source paths.
- `SOURCE_MANIFEST.json` records every final source SHA256 and Git blob.
- `EXPORT_MANIFEST.json` lists every lossless archive member and its size, SHA256 and Git blob.
- `native_evidence.tar.gz` contains 65 members: all 13 final source files, the full baseline projection, original test/source snapshots, receipts, complete logs, and preserved diffs. Its SHA256 is `b50a59b139dda0b7641c94018ad6b71b8e6f79682f6af15c4ebbc8c9ebd1e0c0`, size 1,131,017 bytes.
- The exact archive path is an intentional asset in the existing blob-size allowlist. No threshold, script or wildcard rule changed.

Extract the archive into a fresh private inspection directory and verify the members against `EXPORT_MANIFEST.json`. Archive paths start with `source/` or `evidence/`. Original receipts and logs remain unchanged, including failed attempts. The final source snapshot is independent of the staged PR split: AppServer's seven paths are stage 1; Agentd's six paths are stage 2.

## Observed attempts

| Original job | Outcome | Meaning |
| --- | --- | --- |
| `1a24b97f0c5-e37d-13f68` | child 101 | Newly written fixtures did not compile: Path type comparison and omitted JSONRPCRequest trace fields. No tests executed. |
| `1a24babf050-e37d-13fcd` | child 100 | Compilation succeeded; 5 unit groups passed, 1 fixture failed before admission because it used snake_case instead of the existing camelCase config-write DTO keys. |
| `1a24bb5837d-e37d-13ff3` | wrapper 1 | Corrected remaining unit passed; 2 native-driver scenarios passed; AppServer fix exited 0, then the source-scope guard rejected an unrelated automatic old-test edit. |
| `1a24bc657ac-e37d-14053` | child 0 | Restored reviewed unrelated edits, completed Agentd fix and final fmt. No tests repeated. |

Attempt 03 unit nextest ID: `62c24f38-09c4-427c-8c97-29f70284c3c6`, 1 passed, 313 skipped, 0.150 seconds. The preceding five passes are in attempt 02's full log (nextest `6ed2a35a-a085-4ffa-8a7e-db7eca3ac8df`).
Attempt 03 integration nextest ID: `fe7add4c-8a20-410c-bf12-59731daef40a`, 2 passed, 0 skipped, 19.024 seconds; the command including compilation took 386.880 seconds.
AppServer fix took 482.252 seconds; Agentd fix took 268.847 seconds; final fmt took 3.967 seconds. These are actual runner observations, not training benchmarks.

## Boundaries enforced

The capability is an opaque, non-serializable same-process value. Its explicit constructor requires canonical, disjoint, same-user source/runtime homes, private credential files, and a fixed workspace. Directory identities are retained and rechecked. Source and runtime auth configuration, managed login/workspace constraints, credential-store mode and complete provider selection must agree; neither side silently overrides the other.

This first stage supports an existing **file-backed ordinary ChatGPT account**. API keys, internal ChatGPT token injection, workload-selected authentication and process-selected access-token replacement are refused. The ordinary AuthManager retains its source store and refresh implementation. The original account is pinned in that manager so later reloads refuse a different account or API-key replacement. The tests execute normal manager reload with synthetic same-account rotation and incompatible replacements. A real OAuth HTTP refresh exchange has not been qualified by this test suite.

Borrowed clients cannot log in, log out, cancel login, configure/discover Bedrock, export auth tokens, mutate auth-bearing configuration, import external configuration, resume/fork old threads, replace thread settings, or enable/pair remote control. New thread/turn requests retain the fixed workspace and provider. Non-empty extra environments and any runtime workspace-root override are refused. Explicit empty environment selections are allowed because the actual native driver sends `Some([])` and the existing AppServer interprets this as no extra environment.

The actual integration confirms an independent initialize home, unchanged source credentials, no runtime auth.json copy, rejected account mutation/token export, and a single authorized terminal provider request. Shared-UID hostile process replacement, a compromised OS, coordinated state rollback, and availability of the source account are outside this local isolation claim.

## Remaining deployment work

This source qualification does not claim a live Mac Agentd, a production provider turn, a FinalUse service, an Observer, or a learning host. Those require the separately qualified lifecycle launcher and the operator runtime, with their actual process and authority identities recorded. No real credential or private user conversation is included in this evidence.
