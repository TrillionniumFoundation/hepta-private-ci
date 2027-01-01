# realtime_conversation.rs — full semantic read

85f blob 879c2117d8c81e42c366ce8c9fad0fbac7feb1ae; 89649 bytes; continuous 1–2544 EOF. Fixed e336 main is exactly identical. The external tests file and bem/existing_call/sideband modules have not been read by this batch and gain no credit.

## Real media/provider path

Constants 91–114 define audio256, text64, handoff64 and output256 queues; startup5300/assistant1000 estimated-token budgets, initial128 items/8192 tokens and mode8192 tokens. start (528–697) takes/stops the previous state, then selects WebRTC call creation, existing-call attachment, or the actual RealtimeWebsocketClient connection. The ordinary socket's writer/events are passed to spawn_realtime_input_task. This is real provider transport, not an enum-only audio demo, but no local HCSN/Cell/NDU call is present here.

734–756 audio_in uses try_send: Full warns and returns Ok, Closed returns InvalidRequest. Text/handoff/speech paths await bounded send instead. These are different congestion contracts; do not call the audio ACK lossless. 2481–2496 base64 decoding is an output-audio duration fallback using 16-bit samples/channel, not a neural encoder or complete input-format admission.

1489–1629 start_inner sends Started/SDP after setup. Its fanout routes HandoffRequested through RealtimeDelegation to Session.route_realtime_text_input before publishing the realtime event, and may route a final transcript tail. register_fanout_task and finish_if_active use the realtime_active Arc identity to reject stale owners. Thus handoff really reaches later Session text input, without proving a unified local neural initial-state/NDU pipeline.

## Content/version contracts

185–322 keeps head/tail text using UTF-8-safe boundaries. push_str precedes truncation: final retained bytes are bounded, intermediate allocation is not thereby bounded. 877–1000 registers/flushes/removes streamed items; some send errors are deliberately ignored. 2054–2063 delayed flush tasks are separately spawned, not registered in ConversationState's two handles. Do not infer complete lifetime capacity from the text budget.

1173–1290 separates Websocket/WebRTC/ExistingCall, including rejection of overriding existing-call session options. 1309–1432 validates instruction/initial-item budgets, version/output modality and voice; startup-context construction failure becomes empty context. 1435–1487 preserves voice defaults and backend-prefix truncation. 1683–1742 uses existing provider/auth/header functionality, with no cryptanalytic work.

369–418 coalesces V2 response.create while a default response is active; the specific active-response error is deferred. 2086–2285 keeps distinct V1/frameless/V2 handoff messages; V2 stale progress is dropped by handoff id. Writer failures retain the existing ApiError classification. No retries or policies are changed.

## Stop and completion limits

1082–1111 shutdown takes state, sets active=false, cancels the stop token, then awaits input_task and, when appropriate, fanout. Self-finishing fanout uses Detach to avoid self-join. In 1836–1942 the token competes only in the outer select. Once a branch wins, its internal writer/event await is not preempted by that select; pending-outbound replay precedes it altogether. The bounded events_tx.send at2434 and writer roundtrips therefore require separate cancellation review. The input wrapper at1783–1796 can also send an error and flush a transcript after the loop returns. These are precise source obligations, not a claim of an observed hang or hard real-time guarantee.

End sends Closed only after shutdown returns (2515–2539). The full upstream API source in this packet proves that Core's bounded channels do not bound its raw-message pump. No inline tests exist here beyond the external tests module declaration; all tests/H/model/provider actions remain zero.
