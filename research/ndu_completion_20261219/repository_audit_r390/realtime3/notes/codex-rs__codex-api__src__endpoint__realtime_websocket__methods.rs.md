# realtime_websocket/methods.rs — full semantic read

85f blob 7dd84e536613ddb00530f67d276a503c1fb1e299; 108330 bytes; continuous 1–3077 EOF including every inline test at1201–3077. Fixed e336 main is byte-identical. Imported parser/message helpers gain no separate credit.

## Actual socket owner and errors

64–209 WsStream owns a32-slot command channel and pump JoinHandle. Its receive channel at84 is async_channel::unbounded. The pump serializes actual sends/close and socket reads; Ping is answered, Pong ignored, Text/Binary/Close/Frame queued, receive errors queued. request awaits the oneshot result of the real write. Dropping WsStream aborts the pump without awaiting its join.

211–307 separates cloneable writer/events. Writer Arc owns WsStream; events owns the receiver, shared pending queue/transcript and is_closed. 316–409 formats the actual audio/text/session protocol messages. 439–472 chunks frameless context appends. close at411 first changes is_closed, then writes frameless SessionClose and socket close; AlreadyClosed/ConnectionClosed are idempotent outcomes. Cancellation during close is an independent lifecycle obligation, not assumed solved by its flag.

506–596 preserves typed protocol behavior: a queued WsError becomes ApiError; frameless unexpected EOF/non-Normal close is an error, while V1/V2 preserve their legacy EOF behavior. Binary becomes RealtimeEvent::Error. wait_for_session_started requires SessionUpdated and requeues it. A buffer fix must not change read errors into EOF or bypass this handshake.

## P1: unbounded cumulative raw receive storage

At84 the channel is unbounded;155/164 enqueue every raw message/error;516 is the consumer. Keep writer/events alive, pause next_event and send an arbitrary number of individually legal finite Text frames: the pump can retain arbitrarily many frames/bytes. WebSocketConfig::default at1070 limits lower-level message/frame behavior, not total queued messages. The8KiB transcript bound at667 runs after parsing/consumption and cannot bound raw pending frames. Core start_inner/run_realtime_input_task is an actual caller; its256 downstream event capacity also does not backpressure this unbounded pump.

This is a source-reachable resource P1, not an executed OOM/data-loss incident. The already-published same-crate responses buffer supplies the existing1600-message/64MiB contract and one separately owned terminal error slot. A minimal realtime successor should use that contract, preserve normal FIFO and original errors, explicitly terminate overflow, keep Ping/Pong/close semantics and make cloned event handles share one terminal consumer. No arbitrary new cap or unbounded bypass is proposed. A real slow-consumer/socket regression and normal codex-api gate are required; the present packet is audit only.

## Transcript and connection semantics

598–658 reconciles deltas/done and speech/response boundaries; handoff takes the active transcript. 667–763 retains a UTF-8-safe8KiB suffix, but copies/appends first, so no intermediate-allocation claim follows. connect/sideband791–1018 shares the same pump. Sideband retries through max_attempts with backoff except404/410; ExistingCall does not overwrite session configuration; new frameless sessions wait for session.started. TLS/custom CA paths are ordinary existing-library initialization, not algorithm analysis. Header priority1039 is extra over provider with default filling absent entries. Invalid session-id headers are rejected. URL shaping1074–1199 encodes a frameless call id as one path segment and rejects pure dot segments; do not invent traversal from string appearance.

## All inline test source read, no execution

1227–1315 base events;1317–1426 tail-once/reconnect/bounded suffix;1428–1516 termination and HTTP status;1518–1927 transcript/audio/handoff/noop/response parser cases;1930–2188 headers/URLs/sideband;2190–2517 real mock socket exchange;2519–2757 V2 session/tool shape;2759–2873 transcription;2875–2968 V1 compatibility;2970–3077 concurrent send/next_event. The final concurrency test does not exercise sustained unconsumed receive storage. Test definitions are not PASS results.
