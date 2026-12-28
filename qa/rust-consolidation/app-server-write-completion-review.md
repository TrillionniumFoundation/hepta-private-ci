# App-server physical write completion composition

Base: `21cc6732014ed2daf83578842c22aa61814d2b6f`, the root agent's imported native
workspace formatting commit. The learning ACK, Bellman, Cell, NDU, and core
sources are outside this change.

## Stage 1: actual transport completion

The #8803 donor has an unregistered `outbound_router.rs` and seven associated
tests, but the donor's own `OutboundConnectionState` has no
`wait_for_last_write`. Its transport queue also retains only the original
caller's single oneshot sender. Adding an asynchronous relay would violate the
donor regression that completion survives Closed/Forced/Slow removal with no
scheduling hop before the original caller observes it.

`OutgoingWriteCompletion` retains that original sender and an optional shared
write tracker. The actual transport sends the original acknowledgement and
settles the tracker in the same synchronous call. Dropping an uncompleted
write marks the tracker failed; removing the router's connection state cannot
drop an acknowledgement still owned by the real writer. Caller cancellation
does not change a successful physical write into a failed drain. Tracking uses
one counter, one sticky failure bit, and one notification object per connection,
without a growing list of completed receivers or background relay tasks.

The queued completion travels through the existing remote client outbound
queue and `QueuedServerEnvelope` to the actual remote WebSocket writer. The
ordinary WebSocket and in-process writer call sites retain their existing
completion boundary. Stdio now requires `write_all` and `flush` before sending
completion. Remote segment serialization is completed for the whole event
before adding its replay records or sending any success completion; an encoding
failure cannot acknowledge an event whose chunks were skipped.

The public Rust field `QueuedOutgoingMessage::write_complete_tx` now contains
`OutgoingWriteCompletion`; `From<oneshot::Sender<()>>` preserves the ordinary
untracked sender conversion. The complete repository caller search found one
production struct literal requiring adaptation, in app-server's transport
router. JSON-RPC wire types, enrollment, authentication, transport timeouts,
managed policy, and owner cancellation gates are unchanged.

Stage 1 registers six deterministic completion tests, two tests through the
actual stdio writer loop with a controlled flush boundary, and one real loopback
WebSocket JSON-RPC test. The existing remote virtual-client integration test
retains all prior assertions and additionally requires both the original
caller's acknowledgement and tracked completion after reading the actual remote
wire event. These are authored tests, not recorded native passes.

## Validation boundary

This cloud worktree has no Rust compiler, Cargo, rustfmt, or `just`. Native
compilation, formatting, scoped Clippy fix, and `just test -p
codex-app-server-transport -p codex-app-server` belong to the root agent's native
runner. `git diff --check` is the local whitespace validation. No native test
result is inferred from source registration or static review.

Stage 1 alone does not close the router integration: the active app-server
entry still needs to select the router, retain tracking for admitted messages,
and use the final drain boolean in the existing lifecycle completion gate.
