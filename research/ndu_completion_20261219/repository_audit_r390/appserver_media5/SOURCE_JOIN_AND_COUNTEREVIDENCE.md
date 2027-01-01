# Actual media, completion and cost join

## Fixed scope

The five complete canonical files are 292,886 UTF-8 bytes / 7,559 lines at 85f378d4738b655294ff3b31647a2817ba87232c. Parent accepted remaining is f4e9b0e9078802e590ca39b5a85d67f3cc57e481, 1930 rows. Removing these exact ordered rows produces 1925; the five requested credits remain pending Root join.

The once-read main snapshot is e336fc408c75453cd1f33fc5e8ca0b0b34c4896b. TurnProcessor, bespoke handling and TurnAborted are unchanged. Thread lifecycle and ThreadState differ and their complete current originals were independently read. This does not credit other main files or a new whole-repository snapshot.

## Real chain and meanings

1. TurnRequestProcessor validates typed inputs, direct-input policy and current turn/settings, submits Core TurnInputRequest or realtime audio/text/speech Ops, and returns admission/queued responses. Image URL checks and text character limits are specific existing checks; this file does not implement general media-byte decoding or a neural encoder.
2. The per-thread listener consumes Core events, observes cost before raw-event filtering, tracks thread-local history and then emits typed notifications through bespoke handling.
3. Realtime output audio, transcripts and handoffs are mapped from already produced Core/provider events. Several provider events are intentionally ignored. This is not a guarantee of lossless provider-event replay or a direct HCSN/NDU integration.
4. TurnComplete has a real pending_normal_turn_finish_completion wait (or termination) before watch/completed publication. The outer listener cancellation select around this handler exists. Other handlers are not uniformly wrapped in that same cancellation select.
5. TurnAborted is a prompt/context fragment with explicit partial-execution/background-process language; it is not process cleanup.
6. TurnCostWorker's actual backend returns priced total_usd, subject to auth/provider and telemetry configuration. The worker is bounded best-effort telemetry: try_send loss at 16384 observations, at most 4096 tracked turns, 100-turn query batches, 15-second query timeouts, 150-second polls and at most five failed polls before dropping an entry. Auth changes clear tracked/queued observations. Priced response_count must cover the expected count before telemetry recording. It does not return the price to admission or an NDU policy in this source. This is neither complete lossless billing nor evidence that all physical costs have been calibrated.

The cost worker support original (08c9b82bf0f5229de1b487d83d2982132e32a329) was fully read and is byte-identical at the fixed main, but was already outside the remaining set and earns zero new credit.

## Current-main lifecycle changes

Current ThreadStateManager owns listener/unload task joins behind a registration-closed barrier. Shutdown aborts before taking per-state locks and a separate drain retains joins even if a waiting caller is cancelled. The lifecycle source registers both task categories and rejects registration after closure. These current changes are preserved in full with exact diffs; old85 detached-task descriptions are not silently applied to main.

## Potential stale removal: obligation, not established P1

The local generation guard precedes a global ThreadId-only listener-command removal. A hypothetical different-Arc replacement needs actual caller ordering before it establishes a defect. The inspected current thread_revert caller subscribes before shutdown, drains ShutdownComplete, preserves the same ThreadState and increments its generation through replacement. Normal attach has a pending-unload guard; current global shutdown closes registration before drain. These concrete barriers refute a blanket claim that ordinary replacement necessarily loses the new sender.

Other teardown/recreate paths and any blocking callback interleaving remain a separately scoped review obligation. No incident, deterministic runtime reproduction, production P1 or source fix is claimed for this shape alone. Likewise, the interrupt id-check/await/Op boundary and the producer ordering behind summary.last_error need their actual Core callers before classification.

## Discovery and support scope

Git code search returned an index commit c73df62389b7256f3d69d7ff3fcd0ff4802b61bd. It was used only to locate paths. The thread_processor source and read ranges were fetched at fixed e336, not inferred from the search index. Its 6537-line full body was fetched but only ranges 1021–1225 and 2321–2510 were semantically read; no full-file credit is requested. The packet retains exact excerpts plus the original full content pin.

All existing inline tests in the five canonical files were read as source. No test, H, model/provider, formatting or ordinary ref update was run.
