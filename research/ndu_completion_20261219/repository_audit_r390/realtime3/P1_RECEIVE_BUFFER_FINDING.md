# Source-reachable cumulative realtime receive buffer

Status: SOURCE_ONLY finding and minimal design; no runtime incident, reproduction, compiler or test result.

## Exact source and real caller

The fixed85/main-e336 methods.rs original is 7dd84e536613ddb00530f67d276a503c1fb1e299. WsStream::new creates an async_channel::unbounded queue (line84), and its socket pump enqueues raw Text/Binary/Close/Frame and errors (lines118–165). RealtimeWebsocketEvents::next_event consumes at516. The complete Core original 879c2117d8c81e42c366ce8c9fad0fbac7feb1ae connects this client at654–676 and consumes through run_realtime_input_task at1836 onward. This is an actual application path.

Hold a writer and events handle alive; pause next_event; allow the connected endpoint to send N finite, individually legal text messages. Each completed pump iteration can retain another message. No count or cumulative-payload admission exists on this queue. A finite default per-message limit cannot bound N; the8KiB transcript suffix only applies after dequeue/parse. Core's bounded256 event queue is downstream and cannot constrain this queue while its own consumer is stalled. Drop abort helps once the final writer owner drops, not while a live slow consumer retains it.

## Existing repair contract, not an invented limit

Research commit2fd2ced96fead51c789628a6adb7706126c5c817 already contains responses_websocket_buffer.rs a525e04e6a306225764b6a00b0c82583838bc0d1. Its complete97 lines were read: MESSAGE_LIMIT1600, PAYLOAD_LIMIT64MiB, semaphore-owned payload reservations, try_send and one independent owned terminal error plus display watch. Original WsError on a full queue is preserved. The corresponding response caller first195 lines were read, not its whole1502-line file.

The realtime adaptation must preserve cloneable event handles with shared one-time terminal ownership, ordinary FIFO/error/EOF distinctions, handshake acceptance, ping/pong and close/drop. It must not wait indefinitely on a full queue inside the pump or move overflow into another unbounded buffer. Reuse the published caps; do not change provider permissions/features/lock/retries.

Proposed meaningful source regressions: real WsStream pump with a deliberately non-consuming events handle, count overflow including zero-payload frames, total payload overflow with individually valid messages, original terminal error once, ordinary order/error and frameless session-start behavior, and drop cleanup. Tests must use the normal codex-api gate and remain UNRUN until actually executed. No candidate is applied by this audit packet.

## Separate cancellation obligation

Core stop_token is observed at the outer input select; already-selected branch awaits and the post-loop error/tail sends are not automatically cancelled. That issue needs its own complete lifecycle design. It is not claimed fixed by bounding raw receive storage and must not be silently bundled into the queue patch.
