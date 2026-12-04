# Native trace source owner audit

Source: local integrated commit `444b72a1947184c1250dbaa112cf790780e79927`, tree `54e6f3fef1c9ae233fc335e5417ce11f0d13b714`. This is a read-only source audit during the single native qualification run. `native-trace-owner-inventory.json` records the exact Git blob and SHA-256 for the 17 principal files inspected. No user history was opened and no permission was created or inferred.

## Finding

The actual native Worker has a durable original **terminal output**, but the current binary does not retain a durable original **prompt plus tool trajectory**. Its terminal ledger row is a commitment and signed observation, not a training batch. The existing optional full-turn capture owner is process-local, is disabled by default, and has no production caller in this source tree. The ordinary Codex thread store retains a richer subset of events in other execution modes; this native path deliberately requests ephemeral threads.

Therefore an adapter can reuse existing owners and exact content, but it cannot construct an authorized prompt/action training row from the capture ledger digests alone. A current source-use permission and a separate model-update admission are still required; neither a physical execution authorization nor a content hash supplies them.

## Actual native producer and durable owner

| Fact | Exact source location | Consequence |
| --- | --- | --- |
| The actual binary builds `AppServerModelDriver::new(worker).with_turn_start_authorizer(...)`, then opens `DurableInferenceControl`, and reads bounded stdin. | `codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs:51–77` | This is the real composition point for a future explicit raw-source opt-in. The existing capture configuration selects the terminal learning endpoint, not the optional raw observation owner. |
| Native request persistence records request identity and `payload_digest`; `NativeRunOutput` contains `output: String`, terminal/thread/turn/model/provider/token/authority correlation. | `codex-rs/hepta-infer-core/src/native_control.rs:19–26,68–86,203–216` | Exact settled terminal text exists in the physical journal. The prompt body is not part of `NativeRequest`. |
| `settle_native` appends `Event::Observe`, and `native_record(request_id)` returns the original retained record. | `codex-rs/hepta-infer-core/src/native_control.rs:448–472` | The existing owner is the appropriate source for physical output readback. A new consumer must not invent a parallel journal writer. |
| Open takes the original file lock before replay; append writes, flushes, and calls `sync_all`, fencing uncertain persistence. | `codex-rs/hepta-infer-core/src/durable_control.rs:194–276,480–506` | Opening another `DurableInferenceControl` while the Worker owns it is not a live read adapter. A caller must borrow the original owner or use an explicit owner port. A cold replay is not a reconstruction of a private live provenance token. |
| Existing journal limits are 16,384 records, 64 MiB total, and 8 MiB per line. | `codex-rs/hepta-infer-core/src/durable_control.rs:21–24` | Any source extension must account for these actual bounded costs; it cannot append unbounded raw streams. |
| Capture request stores exact bounded Observer JSON and a digest of the full physical record; response bytes remain an untrusted claim until the learning owner verifies them. | `codex-rs/hepta-infer-core/src/native_capture_journal.rs:20–62,65–85` | A durable commitment exists, including full terminal output in the Observer payload. This is not a content-addressed blob availability service or a grant to train. |
| The Observer payload includes the actual `NativeRunOutput` and validates its text digest against the terminal binding. | `codex-rs/hepta-infer-worker-host/src/native_terminal_observer_wire.rs:25–35,68–84` | Output bytes need not be invented or reverse-engineered from a digest. Prompt and intermediate tool events are not supplied by this binding. |

The physical journal's capture request bound is 64 KiB, while the underlying native output accumulator allows up to 1 MiB. This audit does not claim every physically valid output can also fit a learning capture request. A capture refusal must preserve the original physical result.

## Existing raw-turn owner and its missing caller

`NativeObservedTurnV1` has private construction and retains the exact serialized `TurnStartParams`, a typed actual `TurnCompletedNotification`, and the settled `NativeRunOutput` as bounded `Arc<[u8]>` values. Its getters are `request_payload`, `terminal_payload`, and `output_payload`; `authority()` is explicitly `DENY_ALL` (`native_turn_capture.rs:38–83`). The request payload includes the additional context serialized for the actual send. The terminal DTO does not claim to include every preceding delta.

`NativeTurnObservationOwnerV1` owns a mutex-protected map and exposes local `get`/`take`, with 1–256 records, 1–16 MiB retained payload capacity, and a 2 MiB per-record bound (`native_turn_capture.rs:28,85–170`). It has no durable file, remote lookup, or constructor that grants a Replay use from decoded bytes. `publish` is private to the live driver. The live driver calls it only after original durable settlement (`native_run_control.rs:175–185`). A cold native replay does not synthesize this opaque live value.

`AppServerModelDriver::new` sets `observation_owner: None`; `with_observation_owner` is the explicit composition method (`native_app_server.rs:204,227,239–245`). A repository-wide production-source search at this exact commit:

```text
git grep -n 'with_observation_owner' 444b72a -- codex-rs ':!**/*tests*' ':!qualification'
```

returns only the method definition at `native_app_server.rs:239`. Existing tests exercise the optional driver owner, but the actual Worker binary does not call it. Test qualification is not evidence of real user prompt capture.

## Why the ordinary session files do not fill this gap

The native driver requests `ThreadStartParams { ephemeral: Some(true), ... }` (`native_app_server.rs:562–570`). In the actual session owner, `config.ephemeral` suppresses thread persistence and the state database (`codex-rs/core/src/session/session.rs:924–927,1011–1018`). Searching a user's ordinary sessions directory is therefore not a source readback for this native execution.

The native event collector accumulates matching `AgentMessageDelta` text, token counts, and the terminal receipt, while other notifications fall through (`native_app_server.rs:1484–1560`). It refuses approval/tool requests through this profile (`native_app_server.rs:1110–1126`). This collector does not promise a complete tool trajectory, teacher logits, or a provider's hidden reasoning.

For separately authorized ordinary Codex sessions, existing owners do provide richer data:

| Existing owner | Available original | Limits relevant to an adapter |
| --- | --- | --- |
| `RolloutRecorder::record_canonical_items`, `persist`, and `flush` (`codex-rs/rollout/src/recorder.rs:949–1008`) | Canonical filtered rollout items written through the original recorder. | The policy intentionally omits some response/event variants; it is not an all-events wire transcript. |
| `should_persist_response_item` (`codex-rs/rollout/src/policy.rs:42–61`) | Messages, agent messages, reasoning items supplied by that API, local shell/function/custom tool calls and results, and other explicitly enumerated items. | This is storage policy, not training permission. A distinct memories policy excludes developer messages and several item types (`policy.rs:66–84`). |
| Local thread-store read (`codex-rs/thread-store/src/local/read_thread.rs:28–43,106–114,222–237`) | Existing thread history through original store read paths, with the requested thread identity checked against the actual rollout metadata before trusting its history. | A pathname alone is not identity or authority. Legacy `include_history` and paginated history are different modes. |
| Paginated thread history (`codex-rs/thread-store/src/local/thread_history/read.rs`) | Bounded thread/turn/item cursors resolved against current lineage. | References are thread and ordinal/lineage identities; they are not immutable content-addressed originals with a learning capability. |
| Existing live thread writer (`codex-rs/thread-store/src/local/live_writer.rs:28–39,136–170`) | Owner-controlled append/flush under the per-thread writer coordination. | Preserve that original writer and its lineage rules; do not add a parallel filesystem capture writer. |

Ordinary rollout files use mutable append paths under the session hierarchy (`recorder.rs:1607–1645`) and JSONL records with timestamps/ordinals (`recorder.rs:1952–1973`). The inspected recorder implements flush but contains no `sync_all` or `sync_data` call. This source audit consequently does not describe ordinary rollout flush as the same witnessed power-loss durability contract as the learning ledger.

## Permission and next smallest genuine integration

The existing `AgentdSharedReplayHostV1::new` freezes a `SharedExperiencePurposeV1::Replay { parameter_scope, artifact_consumer }` for the exact consumer; `read_source` invokes the original `CognitiveStore::read_shared_experience` with that purpose (`codex-rs/hepta-agentd/src/shared_terminal_cell.rs:181–225`). The capture descriptor's `native.terminal` use cannot silently become a different feature-training scope or a Memory write grant. Nor does the physical FinalUse authorization authorize a model update.

A future minimal implementation should attach the existing observation owner at the real Worker composition point only under an explicit configuration, and retain/export the bounded original payload through the original durable owner or a formal owner-controlled port. Its source reference must bind the actual agent/generation/request/turn, physical record frontier, exact serialized input and output, and the selected projection. It should preserve the original owner lock and unknown-result recovery behavior. Any raw content persistence needs an explicit original-owner storage contract; adding a hash field alone does not make the underlying bytes available.

The next training source adapter must then perform current source-use readback and separate model-update admission before fitting. An output-only readback can reuse the existing physical journal today, but it still lacks the prompt/tool-action source and permission required by the requested trajectory imitation system. The ordinary thread store is another potential producer, requiring its actual bounded read interface and current lineage binding rather than filesystem scanning or copying.

These are source-backed implementation boundaries. They do not claim production user enrollment, a complete external-agent trace importer, model-update permission, or a trained foundation model.
