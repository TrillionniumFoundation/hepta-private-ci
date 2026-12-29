# Common Rust source gate and current CLI binding

The merged source at commit `e5015a496f2f9a67975d40cd446439ed45cc4730` passed the unchanged repository `just test` gate for Agentd, NDU and Bellman. **555 distinct tests passed; 6 tests were skipped by the existing local profile.** Three terminal capture tests were then rechecked against a CLI genuinely rebuilt from the same source and all three passed. This is 555 distinct tests, with 3 repeated checks, not 558 different tests.

| Gate | Actual outcome |
| --- | --- |
| `just test -p codex-hepta-agentd -p codex-hepta-ndu -p codex-hepta-bellman-operator --locked` | exit 0; 555 passed / 6 skipped |
| Agentd executed cases | 331 |
| NDU executed cases | 159 |
| Bellman executed cases | 65 |
| Current `codex-cli` build | exit 0; CLI and actual NDU dependency compiler artifacts retained |
| Three terminal targets using explicit current CLI path | exit 0; 3 passed |
| Source tree and gate configuration | unchanged before and after |

The common Git tree is `28f702573e913d65b9075daa180a4c0f6dc6ee8d`. The complete frozen tracked-file index is in the archive, SHA256 `d8456232d45a8dce2794a769bf2bf325d0a193247f076f14a3d222202f7e5210`. Subsequent documentation or evidence-only commits can reuse this result only after confirming their relevant Rust and gate inputs remain byte-identical; this package does not certify later Rust changes.

## Preserve the actual failures and the recovery

Attempt 009's explicit shallow fetch failed because a historical ancestor was absent in the borrowed shallow object store. The current commit, its tree, and all checkout objects had arrived. Attempt 010 then performed a local checkout and verified the complete exact tree and clean index without an additional fetch. The failed fetch is not relabelled as a successful fetch and the historical ancestry is not claimed complete.

The standard test command in attempt 011 returned 0. Its evidence collector returned 1 because it searched the reused Cargo build target for JUnit, found an old 324-test report, and correctly rejected that report as stale. That original `RESULT.json` still says `passed: false`. The actual fresh 555-test JUnit was under the current workspace's Nextest store. Attempt 014 copied and verified that existing fresh report without invoking any tests. Both locations, original timestamps, raw hashes and the collector failure are retained. The six skipped cases appear in the console summary; the JUnit contains 555 executed cases and zero skipped elements.

During the standard gate Cargo waited for a separately owned package-cache lock. We inspected the holder read-only and let it finish normally. The 604.723214-second command wall time includes waiting and compilation; Nextest reported 19.675 seconds for the test run. It is not presented as 604 seconds of test execution.

## Why the CLI was rebuilt

A conservative normal/build dependency walk found the changed NDU crate reachable through `codex-cli → codex-hepta-native-gateway → codex-hepta-runtime → codex-hepta-control-plane → codex-hepta-ndu`. Agentd and Bellman were absent from that over-approximation. Presence alone would not prove an active feature, so the actual build's compiler events were also retained; they show NDU and the CLI rebuilt.

The initial three terminal capture cases used the pre-existing CLI lookup. Attempt 015 therefore built once:

```bash
cargo build --locked -p codex-cli --bin codex --message-format=json-render-diagnostics
```

The actual compiler output was copied to a task-owned executable and checked before and after the supplement. Its size is 1,457,395,496 bytes and its SHA256 is `d6396519453ab3a75031d2c1435389d8cd68c7f4cae7a4b804ab853e697db949`. The full binary is not embedded in Git. `HEPTA_COGNITIVE_TEST_CODEX_EXE` explicitly selected it for:

```bash
just test -p codex-hepta-agentd --locked \
  --test native_terminal_capture_driver \
  --test native_terminal_capture_durable_driver \
  --test native_terminal_capture_durable_history
```

The CLI build took 225.590800 seconds and this supplement 2.449274 seconds by the saved child-process wall measurements. These measurements exclude authoring, connector latency and publication work.

The executed environment reused the existing build and registry caches, used `CARGO_NET_OFFLINE=true` and four build jobs, and retained the repository's local profile, feature selection, retry/skip configuration and default debug build settings. No Rust source, canonical admission policy, test expectation, allowlist or sandbox setting was changed by this validation.

## Verify this publication

Run the standalone standard-library receipt verifier:

```bash
python3 -B research/cell_rsi_audit_20261228/validation/common_rust_gate/verify.py
```

It checks every public file and archive part, reconstructs the complete projected evidence archive in memory, counts the JUnit cases, binds the source freezes and CLI compiler events, and confirms the original failure remains visible. It does not execute tests, the CLI, or any native artifact.

`ARCHIVE.json` lists all logical members with original and projected hashes. Concatenate the ordered parts from `ARCHIVE.json.parts` to recover the gzip archive. Every part is at most 480,000 bytes and every published blob is below the repository's 512,000-byte limit. The full compiler JSON stream, warnings, process logs, test logs, source index, failed attempt records and connector observations are retained.

Only operator account paths and operational endpoint labels are projected. Original unprojected members and a deterministic raw archive remain in the private task workspace; their hashes and a projected locator are recorded. The public bytes have their own hashes. Where connector responses encode streams as both text and hex, the public copy removes both original forms and stores the projected stream plus its original hash, so the hex cannot silently disclose removed paths. The original private preimages are not recoverable from this publication and are not claimed to have been independently verified by its public verifier.

This establishes scoped implementation regression evidence. It does not establish general RSI, unbiased production learning credit, owner resource authorization, live host composition, or the later final documentation gate.
