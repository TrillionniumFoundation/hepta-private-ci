# Native final-answer capability: actual lifecycle capture

## Scope and result

This stage extends the live `AppServerModelDriver` observation path. A successful, durably settled native turn can expose an immutable process-local `NativeObservedFinalAnswerV1` only after the driver observes a complete, internally consistent agent-message lifecycle on its original transport. The value retains the original typed `ItemCompleted` message with explicit `final_answer` phase. It is not reconstructed from a journal, a terminal summary, an exported JSON file, or the aggregate output string.

The native validation completed with **10 tests passed, 115 filtered out**, across two binaries. Seven new focused unit tests, two existing capture guards, and one actual AppServer/agentd/native-driver integration were selected. The integration used the pinned source-built Codex executable and synthetic provider responses with an independent test-only signer. It made exactly three provider calls. This is not a human session, a production grant, a training admission, or evidence of useful work.

This stage is based on upstream commit `22e1d3ddd5817519451fcd27f14a05970a0958dd` (PR #8055). It changes seven Rust files and does not alter the CLI export schema or the existing V1 turn digest. The separate decoder follow-up is necessary before treating malformed known lifecycle messages as a closed receive boundary; see the limitation below.

## Capability and binding

`NativeObservedTurnV1::final_answer()` returns a reference to the private capability or a typed refusal. There is no public constructor or Deserialize implementation. The capability exposes the original typed item, its exact serialized completion payload, and digests of that completion and the observed agent-message stream. Its final digest commits to the existing turn observation digest, the stream digest, and the selected completion digest. Consequently, the original request, transport identity, terminal, and durable settled output remain bound through the existing observation. Consumers must also bind the new final-answer digest; the unchanged V1 digest alone cannot distinguish different observed message streams.

The collector requires the actual matching `TurnStarted` marker, then matching started/completed message pairs. It fails closed on duplicate or conflicting item lifecycles, contradictory or unknown completed phases, missing starts, incomplete items, missing or multiple final answers, invalid identifiers, transport loss, lag, and configured size limits. Started items may omit their phase; the authoritative completed item must have an explicit known phase. Other turns are not promoted into the selected turn.

The collector bounds the observed message stream to 256 events and 256 KiB, with item identifiers bounded to 512 bytes. Owner accounting charges retained serialized completion bytes and their typed clone conservatively at twice the serialized payload size; this is a payload retention budget, not an exact Rust RSS measurement. Final-answer refusal is independent of model success and ordinary observation availability. Original turn capture is retained when its own payload budget fits, even if final capability retention is refused.

A terminal `Summary` remains a summary. Where terminal items are present, they must agree with actually observed message completions. A `NotLoaded` terminal can be supported by the complete live lifecycle instead of being relabelled as `Full`. Sealing occurs after the successful original terminal and durable settlement. Replay does not create a new collector or a fresh capability. Authority remains deny-all.

## Native verification

Original preparation job: `1a24b50481a-e37d-13d6f`.

Original validation job: `1a24b515cb1-e37d-13d7b`, key `hepta-native-final-answer-dcd208d0bfcd-test-v1`.

The independent native copy verified 11,437 baseline blobs and modes: the earlier 11,434-file native projection plus the already-published capture changes. Its honest local projection commit is `58c1ca25fc5b0ac92787a37e740943ad791c6a09`; this is explicitly not the upstream source commit. The compiler used the pre-existing shared cache under its original inode-checked exclusive lock. No active service was replaced.

Commands, in order:

```sh
just fmt --base HEAD
just test --locked --offline -p codex-hepta-infer-worker-host \
  --lib --test native_final_answer_capture \
  -E 'test(final_answer_) or test(native_driver_captures_live_final_items) or test(native_app_server::tests::capture_tests)' \
  --test-threads 2 --retries 0
just fix -p codex-hepta-infer-worker-host --locked --offline \
  --lib --test native_final_answer_capture
just fmt --base HEAD
```

The test command completed in 61.669453541 seconds including build; nextest reported 9.735 seconds. Run ID: `b59419c4-1440-4214-9951-02181fa442b2`. The actual driver integration took 9.341 seconds. The source-built Codex executable SHA256 is `d9d167943ecbe9efad7c5e412212713b932b6d6abcaf120d0a93df9c58fb342d`.

The three actual provider cases were: commentary followed by one explicit final answer with a real `Summary` terminal; a successful turn with absent completed phase, refused as unknown; and a successful turn with two explicit finals, refused as ambiguous. A fresh observation owner around durable replay received no fresh observation or capability and caused no extra issuer or provider call. Aggregate output containing commentary was never substituted for the final message.

Scoped fix and final fmt succeeded. Fix changed only the integration driver's closure from a redundant `Ok(...?)` to its direct Result expression. The product implementation bytes were unchanged. Both the exact tested bytes and the mechanical post-fix diff are archived. Tests were not rerun after fix/fmt, in accordance with repository instructions. The seven-path scope guard passed.

## Receive-boundary follow-up

Review after this test found that `app-server-client` silently ignored decoding failures for recognized lifecycle notification methods. If both a started and completed item were silently dropped, this collector could not infer that missing pair from events it never received. Stage 1 therefore does not close malformed-wire completeness by itself. A separate, explicitly reviewed client change makes decoding failures for `turn/started`, `item/started`, `item/completed`, and `turn/completed` terminate and fence the original connection, while retaining compatibility for unknown method names. Its parser, actual transport, and failed-driver evidence belongs to the follow-up commit, not the 10 tests reported here.

## Evidence

`SOURCE_MANIFEST.json` identifies the seven final source blobs. `stage1/` contains the original job start/status, native preparation receipt, reproducible runner, exact tested source, raw stderr/stdout, and post-fix diff. `EVIDENCE_MANIFEST.json` binds the archived files. All provider payloads and signer material in these tests are synthetic. No real user conversation or production credential is included.
