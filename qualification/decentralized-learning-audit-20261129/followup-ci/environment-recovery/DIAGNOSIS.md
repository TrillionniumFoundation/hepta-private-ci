# Windows environment recovery: exact-source diagnosis

## Observed failure and scope

PR #7430 head `b81713c2c7632d8c4450e79d2937e633d22bef42`, run 46292133405, Windows shard 1 job 141437984627. The native `exec-server-environment-test` ran four tests: three passed, and `capability_discovery_retries_executor_disconnect_within_same_request` returned `exec-server transport disconnected`. Libtest reported 8.85 seconds for the full four-test target. The later test-log tail repeats the same execution, not a retry.

The full original job log is 404,043 UTF-8 bytes, SHA-256 `ce2038e6f1a65206d230833b87d5a5fd4e51554592074aa89e5b2aea9a89b8d6`, retained by root at `/tmp/c157b0961ca8-environment-recovery/job141437984627.log`. This review read current exact-head GitHub source and verified the local test and environment implementation match their remote Git blobs. No local test, compilation, timing experiment, production edit, or change to 8/9/12-second limits, one replay, or original assertions occurred.

## Confirmed source behavior

| Stage | Source at the exact head | Behavior and implication |
| --- | --- | --- |
| Failure injector | tests/environment.rs:189–224 | One task owns the TCP listener and sequentially proxies each WebSocket connection. The first observed capability RPC increments the attempt counter then breaks only the inner loop, dropping both streams; later capability RPCs sleep nine seconds before forwarding. |
| Listener lifetime hole | same test:191–218 | Both handshakes, both WebSocket receive results and both sends use `?` in the listener task. Any such error ends the entire listener. JSON parsing also uses `?`, correctly remaining a fatal fixture error. |
| Unobserved task failure | same test:189,248–257 | `_proxy_task` is retained only as an AbortOnDropHandle. Its result is never awaited. The twelve-second timeout only awaits discovery; a failed proxy can therefore be reported later as an undifferentiated client disconnect. |
| Single replay | src/environment.rs:939–980 | Subscribe to the connection watch before the original request. On a retryable error, wait at most eight seconds for readiness, then call discovery once more; the nine-second successful second RPC is outside this eight-second recovery wait. |
| Shared recovered client | src/client.rs:1092–1106; client_recovery.rs:441–459 | Readiness derives from the current RPC inside the original client's shared Inner. Installing a recovered RPC updates that same Inner, so the cloned client captured by the discovery closure can use the new transport. This path does not inherently require replacing the Lazy client. |
| Disconnect publication | src/connection.rs:637–645; rpc.rs:375–381,494–495 | Transport marks the disconnected watch before delivering the event; the RPC reader marks closed before draining pending calls. The high-level discovery wait therefore need not misread the failed RPC as ready merely because its recovery event is delivered later. |
| Recovery watch | src/client.rs:286–310,679–689; client_recovery.rs:325–355,441–464 | The existing client attaches the Lazy client's watch sender. Recovering and Connected are published through it. Since discovery subscribed before issuing its request, a change between readiness checking and changed().await remains observable. No Notify-style lost-wakeup was found in this inspected path. This is static reasoning, not an executed concurrency proof. |
| Session reattachment | server/session_registry.rs:79–98 | A resume while the old attachment is active returns the explicit session-already-attached error. Detachment happens after old connection shutdown: server/processor.rs:206–208, server/handler.rs:110–116. |
| Expected recovery retry | client_recovery.rs:358–422,810–826 | Session-already-attached is retryable. A WebSocket session retry uses the existing 100 ms interval, within the original 25-second non-unit-test session recovery deadline. The outer capability readiness wait remains eight seconds. These separate deadlines must not be conflated. |
| Failed attempt teardown | client_recovery.rs:466–490; rpc.rs:663–670 | When initialization fails, the attempt's RpcClient is dropped and its transport/reader tasks are aborted. This can end a physical WebSocket without completing a close handshake. |
| Existing fixture contrast | tests/common/exec_server.rs:361–368 | The generic disconnectable raw TCP proxy already treats a completed/failed per-connection copy as local to that connection and keeps accepting; it does not parse or delay capability RPCs, so it is not a direct replacement for this test. |

## Specific possible interleaving, not an observed cause claim

1. The fixture intentionally drops the first capability connection.
2. Client recovery connects before the old server connection completes shutdown and detaches.
3. The server rejects that physical resume with the documented retryable session-already-attached error.
4. The client tears down the failed resume transport and prepares its next normal recovery attempt.
5. The fixture's WebSocket read or write sees that physical connection termination as an error. Its `?` exits the task and drops the listener.
6. Further client attempts cannot reach the proxy. The eight-second readiness wait expires and returns the original generic disconnect.

Every control-flow edge above exists in the inspected exact source. The CI log does not record the proxy result, connection count, resume response, or discovery attempt counter on failure. It therefore does not establish that this exact interleaving occurred. Scheduling delay, another proxy error, or a product recovery defect remain live explanations. The 8.85-second total is compatible with an eight-second failed readiness wait; it is not proof of that path and cannot establish whether the second discovery RPC started.

## Smallest useful next observation

Keep every original limit, retry and success assertion. Make the listener task result visible and attach operation-specific context to its existing fallible operations. Either await it in a `tokio::select!` alongside the discovery future **inside the existing twelve-second timeout**, or inspect and await the handle only when it is already finished before converting the snapshot's result. The concurrent variant observes an early proxy exit promptly; it does not grant additional time or additional requests.

For the concurrent variant, keep `AbortOnDropHandle` and change only its binding to `mut proxy_task`. Replace the awaited future inside the existing timeout with:

```rust
async {
    let sandbox_contexts = HashMap::new();
    tokio::select! {
        snapshot = cache.snapshot(&selected_roots, &sandbox_contexts) => {
            Ok::<_, anyhow::Error>(snapshot)
        }
        result = &mut proxy_task => {
            result.context("capability discovery proxy task failed")?
                .context("capability discovery proxy failed")?;
            anyhow::bail!("capability discovery proxy stopped during discovery");
        }
    }
}
```

The existing timeout context then needs the second `?` for the new inner Result. Add concise contexts identifying downstream handshake, upstream connect, downstream read, upstream read and each forwarding direction. Keep malformed JSON as an error. Append the current discovery-attempt count and whether the proxy handle has finished when converting a failed snapshot, so if both branches are ready the report still distinguishes the state. No new production instrumentation is required.

This is a diagnostic candidate, **not a demonstrated fix**. The selected branch can still be the discovery result if both are ready; adding final completed-handle inspection avoids losing an already available fixture error. A more extensive trace is unnecessary unless this narrow observation cannot discriminate the failure.

## If connection-local teardown is confirmed

A fixture correction would keep accepting after narrowly classified closed/reset physical connections while preserving malformed-message/handshake configuration failures as fatal. It must retain and expose per-connection errors on a final failure, keep the deliberate first disconnect, the nine-second second-call delay, the twelve-second overall timeout, and the exact two-attempt assertion. Do not broadly swallow every error, add sleeps, change the eight-second production recovery wait, add retries, or call a successful serial fixture result proof that all recovery concurrency is correct.

Before claiming closure, run the original Windows target at an exact candidate commit through its normal gate, retaining this original failure. A deterministic additional test could force the server-still-attached response before releasing the old attachment, then prove the fixture survives that connection turnover. No such test has been run in this review.
