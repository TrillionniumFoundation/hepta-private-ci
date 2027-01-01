# Source chain and invariants

## Fixed real call chain

At the fixed base, methods.rs lines 79–181 instantiate and run WsStream; 211–308 create the shared writer and cloneable events; 497–596 receive, classify and parse. RealtimeWebsocketClient's connect path constructs WsStream at original lines 979–982. Core realtime_conversation.rs is exact blob 879c2117d8c81e42c366ce8c9fad0fbac7feb1ae: start_inner 546–697 chooses the actual realtime connect/sideband API, run_realtime_input_loop 1836–1945 consumes next_event, handle_server_event 2288–2437 forwards into the bounded Core event channel, and fanout 1568–1619 forwards actual notifications. The Core Session event channel itself is not assumed bounded: this finding requires only a legitimate live caller that pauses this API consumer. No NDU cost or encoder execution is inferred from those notifications.

## Admission and conservation

The shared constants are byte-identical values formerly in responses_websocket_buffer.rs. The old module re-exports them; its remaining source text is unchanged. Realtime uses async_channel::bounded(MESSAGE_LIMIT), so even zero-length messages occupy a count slot. Before try_send, the producer obtains exactly Message::len() permits from a semaphore initialized to PAYLOAD_LIMIT. Every pending BufferedMessage owns those permits. A failed enqueue drops the incoming permit; dequeue moves its Message out and drops its permit. Therefore the sum of charged payload lengths of pending queued objects never exceeds the original PAYLOAD_LIMIT. This is a logical pending-payload claim, not allocator/RSS or predecode safety.

A failed count admission takes the actual WsError out of an Err item, otherwise creates the fixed overflow IO error. A failed byte admission creates that overflow error. One terminal sender is taken once; it performs nonblocking try_send into a distinct one-slot channel before publishing watch=true and closing the message queue. There is one producer and initially empty terminal channel, so Full is not a reachable normal terminal-send result; Closed means all event receivers already abandoned the stream. No unbounded error queue or copied error display is used.

A recv clones the watch receiver, checks its current bool, and prioritizes changed over message recv. Once failed it nonblocking-pops the one owned error. The watch is retained after producer drop, including its final value. Later clone receives return RecvError and Events recognizes the failed marker as end; it does not manufacture an additional Frameless unexpected-EOF error. A normal error admitted before capacity exhaustion remains a FIFO item. The watch check and message receive are not one atomic operation across event clones. An already in-flight recv can select a queued message after the producer publishes failure if it has not observed that publication yet. This patch therefore provides bounded pending storage and one owned terminal error, not an absolute terminal ordering for all concurrent next_event calls. A call that observes failed=true follows the terminal path; unrelated concurrent calls keep their existing consumption semantics.

## Cancellation, clone ownership and close

There is no asynchronous lock around message consumption and no new order between unrelated writer requests. async-channel 2.5.0 clone shares the queue and increments receiver_count; its final receiver drop closes the channel. The producer select includes its Sender::closed() future, so an idle socket does not keep the task alive after all event receivers drop. One clone's drop leaves other clones valid. WsStream Drop still calls abort on the actual pump JoinHandle. These are cooperative Rust/runtime lifecycle claims, not hard real-time join guarantees.

The new recv watch branch disables itself after a closed/unchanged watch, then waits on the ordinary queue; it cannot repeatedly poll an already-closed watch in a busy loop. Pending recv cancellation uses async-channel's existing non-consuming pending operation. Once a message has been handed to the parser, cancellation during transcript handling has the pre-existing consumption semantics; no replay claim is added.

## Primary source contracts read

- async-channel tag v2.5.0, src/lib.rs blob 61e0b53daa797782595e6b329e96b82a0f13730e: 91–109 channel close notifications; 112–145 bounded constructor; 210–310 try_send/closed; 583–679 receiver/drop/recv; 898–919 Clone; 1151–1163 public RecvError; 1274–1317 pending receive implementation. Whole original is included; other portions are identity-only, not full semantic credit.
- Tokio tag tokio-1.53.3, watch.rs blob 96e1dad64f0fb768de7e4375d5b815d515ccf491: 540–573 channel; 605–645 borrow; 780–833 changed cancellation/closed; 1000–1020 Clone/drop; 1025–1085 send. The bool guard is dropped before awaiting. This is the actual locked version, not a newer docs page.
- Pinned tokio-tungstenite 0e5b2d73aa18dd9f0a50ee9ff199d5aef7594186, src/lib.rs blob db8fc290c426227709529f6d3c3296013aeb3052: 45–65 exports; 190–207 socket owner; 280–322 actual Stream error/EOF; 329–405 Sink/close. The normal read error is produced once before the stream becomes fused.
- Repo clippy.toml forbids Tokio mutex guards across await. This design retains cloneable channels instead of serializing recv under such a guard.

No cryptographic algorithm, key, trust setting or authentication boundary is changed or analyzed for weakness.

## Regression meaning and limits

The two pump-bound tests require a Pong after the exact accepted prefix and before the extra frame. The server holds its socket until released by the test. Thus timeout is a failure, and a peer EOF cannot make the bounded-exit assertion pass. Count uses 1600 empty Text messages; byte uses 64 one-MiB Text messages and a one-byte excess. Both remain below the unchanged per-frame limit individually. Terminal consumption uses the actual public event path and concurrent cloned handles.

The cancellation fixture manually polls the receive future Pending while the socket is empty, drops that future, then sends and receives a later frame on a different clone. It does not claim that every internal select subfuture was independently polled; the observable contract is no consumption of later data by a canceled receive. Subsequent last-receiver drop is observed by awaiting the real pump while the peer remains alive. Writer-drop is observed via closure of its real event sender, again with a live peer. Ordinary-error FIFO uses two real session.updated messages followed by peer drop without a close frame.

All seven tests and unchanged existing tests remain UNRUN. These source counterexamples and fixture designs are not actual incident or test-pass claims.
