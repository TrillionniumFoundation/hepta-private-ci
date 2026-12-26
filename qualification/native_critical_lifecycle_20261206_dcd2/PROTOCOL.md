# Critical lifecycle receive-boundary validation

## Fixed scope

The parent final-answer capability is PR #8060, commit `77624dfafc8e230bb1e5310eba6a98589be41c1d`. Its original stage remains frozen separately. This follow-up changes the AppServer client notification decoder and reader behavior, adds focused parser and actual WebSocket tests, and extends the existing actual native-driver fixture with one failed provider turn.

Known methods `turn/started`, `item/started`, `item/completed`, and `turn/completed` are lifecycle-critical. If decoding their payload fails, the reader must deliver an observable disconnection, fail pending requests as InvalidData, and leave its loop. Initialization must return failure instead of constructing a connection. A later valid terminal on the same socket must not restore validity. Error strings identify only the fixed method name, never user payload. Unknown method names remain ignored for forward compatibility.

## Native execution plan

Use the existing isolated native source, exact original cache lock, and pinned source-built Codex executable from the parent stage. No daemon restart, live default change, production grant, or real user conversation is involved. The client is linked into the test process; the AppServer child remains the already-verified source-built binary. No dependencies change.

Run formatting, the finite client selection below, and the single actual native-driver integration. Then run scoped fixes and final formatting. Preserve exact source at each test stage, source hashes after every command, stdout/stderr, wall/CPU costs, and original job identity. No optional retesting follows fix/fmt. A failed attempt is retained and not overwritten.

```sh
just fmt --base HEAD
just test --locked --offline -p codex-app-server-client --lib \
  -E 'test(malformed_lifecycle_) or test(malformed_critical_lifecycle_) or test(unknown_notification_method_) or test(bounded_remote_events_disconnect_and_require_resync_on_overflow)' \
  --test-threads 2 --retries 0
just test --locked --offline -p codex-hepta-infer-worker-host \
  --test native_final_answer_capture --test-threads 2 --retries 0
just fix -p codex-app-server-client --locked --offline --lib
just fix -p codex-hepta-infer-worker-host --locked --offline \
  --lib --test native_final_answer_capture
just fmt --base HEAD
```

The intended client selection is five tests: a parser test covering all four critical names, malformed known notifications fencing an initialized real WebSocket, unknown-name compatibility, malformed notification during initialization, and the existing bounded-event overflow guard. The single driver integration retains the three parent cases and adds a nonretryable synthetic `invalid_prompt` provider failure. It must observe a failed terminal, retain no observation for that failed turn, and make exactly four provider calls overall. Replay still causes no extra call.

The actual WebSocket malformed-message tests and the actual provider-failure driver test are different checks. This protocol does not describe the latter as a malformed wire message injected through the full driver. The composition additionally relies on the parent's actual collector loss refusal and the driver's existing disconnection rejection path.

## Limits

Passing this scope establishes the specified receive boundary and local failure behavior. It does not verify every AppServer notification, every platform or feature combination, a real model-provider session, a production authorization service, training admission, or proof of useful work. The parent final-answer capability still carries deny-all authority.
