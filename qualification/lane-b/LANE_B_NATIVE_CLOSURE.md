# Lane B source contracts and implementation gaps

**Lane:** `LANE-B-RUNTIME`
**Immutable source base:** `7e8379b3954808d4138a7bd2f3773f75691291a3` / tree `ff9fa6baf95a35fd2f49816e0a80097688f2aeeb`
**Exact candidate:** derived from Git at verification time; never hard-coded
**Repository-controlled scope:** documentation, operation inventory and source mapping verified; implementation gaps are reported per module
**External scope:** product execution, deployment, real effects and independent acceptance remain open

## 1. Truth model

The central truth is a closed index. Detailed module roots, ownership, terminal observers, native symbols, delegated callees, tests and external evidence gates live in each module's `IMPLEMENTATION_MAP.json`. This file and `TEST_TRACEABILITY.json` are generated from those maps. A source symbol or fixture is not deployment or external-effect evidence.

## 2. `runtime.supervisor`

Owns generation-fenced process lifecycle, durable bounded restart state and the unified durable release-transition journal; Fleet owns immutable release catalog/allow-revoke admission facts and user-task truth remains outside this module.

The exact process driver, Agentd readiness/drain acknowledgements and current-generation observations establish lifecycle terminality; drain acknowledgement closes admission but never establishes user-task success.

| Operation | Class | Owner entrypoint |
|---|---|---|
| `start_instance` | `owner_native` | `codex-rs/hepta-supervisor/src/supervisor.rs` — `pub fn start(` |
| `observe_health` | `owner_native` | `codex-rs/hepta-supervisor/src/supervisor.rs` — `pub fn tick(` |
| `drain` | `owner_native` | `codex-rs/hepta-supervisor/src/supervisor.rs` — `pub fn drain(` |
| `stop_instance` | `owner_native` | `codex-rs/hepta-supervisor/src/supervisor.rs` — `pub fn stop(` |
| `kill_instance` | `owner_native` | `codex-rs/hepta-supervisor/src/supervisor.rs` — `pub fn kill(` |
| `restart_instance` | `owner_native` | `codex-rs/hepta-supervisor/src/supervisor.rs` — `pub fn restart(` |
| `load_next` | `owner_native` | `codex-rs/hepta-supervisor/src/supervisor.rs` — `pub fn upgrade(` |
| `rollback_release` | `owner_native` | `codex-rs/hepta-supervisor/src/supervisor.rs` — `pub fn rollback(` |
| `signed_upgrade` | `owner_native` | `codex-rs/hepta-supervisor/src/supervisor.rs` — `pub fn apply_production_grant(` |
| `signed_rollback` | `owner_native` | `codex-rs/hepta-supervisor/src/supervisor.rs` — `pub fn apply_production_grant(` |
| `reconcile_signed_intent` | `owner_native` | `codex-rs/hepta-supervisor/src/supervisor.rs` — `pub fn resolve_production_recovery(` |

External evidence gates:

- exact deployed hepta-supervisord binary, host identity and externally pinned production grant/H7 verifier configuration
- target-host startup, watchdog, typed Agentd drain, bounded restart and signed-recovery crash/fault/latency measurements
- deployment and independent verification of the external release-policy/authority distribution feeding Fleet allow/revoke state and signer rotation
- independent operational acceptance of signed upgrade, rollback and recovery outcomes

## 3. `runtime.fleet`

Owns coherent in-memory host enrollment and allocation-lease records. With hia-native enabled, HIA computes lease and three-axis capacity decisions; Rust admits the echoed reply and mutates its existing maps only after every required decision succeeds. Consumers still enforce grants locally.

Current-fence reconciliation records the observed holder disposition; pure allocation arithmetic cannot self-attest use.

| Operation | Class | Owner entrypoint |
|---|---|---|
| `admit_host` | `owner_native` | `codex-rs/hepta-fleet/src/lease_ledger.rs` — `pub fn admit_host(` |
| `allocate` | `owner_native` | `codex-rs/hepta-fleet/src/lease_ledger.rs` — `pub fn issue(` |
| `renew_or_revoke` | `owner_native` | `codex-rs/hepta-fleet/src/lease_ledger.rs` — `pub fn renew_or_revoke(` |

Remaining repository implementation gaps:

- Connect the in-memory lease component to supervisor-owned durable FleetRegistry grants, fences, and a real capacity observer.

External evidence gates:

- real enrolled host capacity observation
- non-test local grant enforcement
- partition and lease-expiry target qualification

## 4. `runtime.agentd`

Owns only ephemeral run admission, immutable snapshot references, and runtime-health composition state.

Agentd preserves dispatch-boundary uncertainty and accepts terminal state only from the delegated execution/effect owner.

| Operation | Class | Owner entrypoint |
|---|---|---|
| `compose_runtime` | `owner_native` | `codex-rs/hepta-agentd/src/lane_b_runtime.rs` — `pub fn compose_runtime(` |
| `start_run` | `owner_native` | `codex-rs/hepta-agentd/src/lane_b_runtime.rs` — `pub fn start_run(` |
| `admit_revalidated_run_start` | `owner_native` | `codex-rs/hepta-agentd/src/lane_b_runtime.rs` — `pub(crate) fn start_revalidated_run_start(` |
| `cancel_run` | `owner_native` | `codex-rs/hepta-agentd/src/lane_b_runtime.rs` — `pub fn cancel_run(` |
| `attach_context` | `owner_native` | `codex-rs/hepta-agentd/src/lane_b_runtime.rs` — `pub fn attach_context(` |
| `daemon_run_lifecycle_control` | `owner_native` | `codex-rs/hepta-agentd/src/state_control.rs` — `crate::AgentdMethod::RunStart` |
| `agentd_neuron_owner` | `owner_native` | `codex-rs/hepta-agentd/src/neuron_runtime.rs` — `pub struct AgentdNeuronOwner` |
| `shared_terminal_cell_train` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_cell.rs` — `pub async fn train(` |
| `shared_terminal_cell_load` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_cell.rs` — `pub async fn load(` |
| `shared_terminal_cell_predict` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_cell.rs` — `pub async fn predict(` |
| `assemble_read_only_cognitive_context` | `owner_native` | `codex-rs/hepta-agentd/src/cognitive_context.rs` — `pub(crate) async fn prepare_with_retrieval_context_and_learning<'host>(` |
| `compile_canonical_context_v1` | `owner_boundary` | `codex-rs/hepta-agentd/src/intelligence_owner_ports.rs` — `fn compile_context(` |
| `evaluate_canonical_ndu` | `owner_boundary` | `codex-rs/hepta-agentd/src/intelligence_owner_ports.rs` — `fn evaluate_utility(` |
| `collect_canonical_neural_signal` | `owner_boundary` | `codex-rs/hepta-agentd/src/intelligence_owner_ports.rs` — `fn collect_neural_signal(` |
| `prepare_native_retrieval_terminal` | `owner_native` | `codex-rs/hepta-agentd/src/native_retrieval_terminal_capture.rs` — `pub(in crate::shared_terminal_runtime) async fn prepare_native_retrieval_terminal(` |
| `commit_native_retrieval_terminal` | `owner_native` | `codex-rs/hepta-agentd/src/native_retrieval_terminal_capture.rs` — `pub(in crate::shared_terminal_runtime) async fn commit_native_retrieval_terminal(` |
| `freeze_retrieval_dataset` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_retrieval_runtime.rs` — `pub(super) fn freeze_retrieval_dataset(` |
| `train_retrieval_bound` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_retrieval_runtime.rs` — `pub(super) async fn train_retrieval_bound(` |
| `revalidate_retrieval_candidate_from_owners` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_retrieval_runtime.rs` — `pub(super) fn revalidate_candidate_from_owners(` |
| `publish_retrieval_candidate_with_current_owners` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_runtime.rs` — `Request::Publish { candidate, request }` |
| `load_retrieval_candidate_with_current_owners` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_runtime.rs` — `Request::Load {` |
| `predict_retrieval_candidate_with_current_owners` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_runtime.rs` — `Request::Predict {` |
| `decode_retrieval_dataset_history` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_retrieval_dataset.rs` — `pub fn decode(bytes: &[u8]) -> Result<Self, SharedTerminalCellError> {` |
| `export_retrieval_dataset_history` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_retrieval_dataset.rs` — `pub fn export_history(&self) -> Result<Vec<u8>, SharedTerminalCellError> {` |
| `restore_retrieval_dataset_from_current_owners` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_runtime.rs` — `Request::RestoreRetrieval { policy_id, history }` |
| `decode_retrieval_publication_history` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_retrieval_publication_history.rs` — `pub fn decode(` |
| `export_retrieval_publication_history` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_retrieval_publication_history.rs` — `pub fn export_retrieval_history(` |
| `restore_retrieval_publication_without_republish` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_retrieval_runtime.rs` — `pub(super) async fn restore_retrieval_publication(` |
| `stable_learned_order_after_original_model_support` | `owner_native` | `codex-rs/hepta-agentd/src/cognitive_ranker.rs` — `pub(crate) fn rank(` |
| `acknowledge_cognitive_context_with_original_retrieval_selector` | `owner_native` | `codex-rs/hepta-agentd/src/cognitive_context_publication.rs` — `pub(crate) async fn acknowledge_with_selector(` |
| `bind_subsequent_retrieval_to_approved_run_input` | `owner_native` | `codex-rs/hepta-agentd/src/state_memory_request.rs` — `pub(crate) async fn response_with_memory_request(` |
| `retrieve_before_run_or_prepared_context_exists` | `owner_native` | `codex-rs/hepta-agentd/src/state_objective_candidates.rs` — `pub(super) async fn objective_candidates_response(` |
| `apply_existing_read_or_abstain_policy_to_actual_candidate_bytes` | `owner_native` | `codex-rs/hepta-agentd/src/cognitive_candidate_delivery.rs` — `pub(super) fn plan_verified_delivery(` |
| `publish_signed_objective_then_read_current_candidates` | `owner_native` | `codex-rs/hepta-agentd/src/state_objective_submit.rs` — `pub(super) async fn submit_objective_candidates_response(` |
| `restore_stored_retrieval_publication` | `owner_native` | `codex-rs/hepta-agentd/src/shared_terminal_runtime.rs` — `Request::RestoreStoredRetrievalPublication` |
| `research_joint_portfolio_v1` | `owner_native` | `codex-rs/hepta-agentd/src/research_joint_portfolio.rs` — `pub struct ResearchJointPortfolioV1` |

Remaining repository implementation gaps:

- Compose the canonical caller through runtime.codex so physical turn start/interrupt and terminal observations are real invocation edges rather than design-only delegated targets.
- Bind current AuthBus/trust revalidation to the durable RunStartRecordV1 before start_revalidated_run_start; raw journal records are not current authentication evidence. Post-dispatch recovery remains Indeterminate and non-redispatchable.
- Compose AgentdNeuronOwner into the daemon-owned run lifecycle once the canonical runtime.agentd coordinator line converges, with selected-artifact/current inference.control/witness dependencies constructed by the registered owner composition rather than an ambient singleton.
- Qualify the approved-run and published-Objective candidate control paths on the combined source in their complete default and native owner inventories, retaining every original authority, deadline, cancellation and failure gate.
- Connect the published-Objective candidate response to the actual canonical production invocation with independently owned legal actions, task UtilityContribution, Neuron signal and Context profile; retrieval rank is not task utility.
- Qualify the signed-submission owner and typed client through the complete original Agentd and Protocol inventories, including actual authentication, SQLite, replay and restart cases.
- Execute all eight native DriverHost consumers and the original separately spawned cold-recovery child on the final source. Both actual Agentd start points use spawn_local and fixture-owned LocalSet; all original IDs, ignored-child selection, budgets and recovery rules are preserved.
- Execute the three real signed-publication, SQLite and control-client delivery cases on the final combined tree, including empty-read abstention and actual publication withdrawal after NDU planning. Preserve every original Agentd test and budget.
- Migrate and qualify the explicit ResearchJointPortfolioV1 path independently of ordinary daemon dispatch. Its joint-model declarations, source hashes and predicted table do not establish authenticated observations, physical execution or authority; preserve the seven original research regressions and separate execution acknowledgements.

External evidence gates:

- deployed Agentd process and authenticated socket identity
- target-host drain/restart/backpressure measurements
- independent acceptance, promotion and release

## 5. `runtime.codex`

The existing App Server and Codex core remain the sole thread, turn, model, and tool execution spine.

The App Server/client path supplies typed process-local terminal and request-level observations; runtime.codex validates exact correlation. External tool/provider terminality remains with its effect owner and target-host trust is independently qualified.

| Operation | Class | Owner entrypoint |
|---|---|---|
| `open_thread` | `resolved_alias_native` | `codex-rs/app-server/src/request_processors/thread_processor.rs` — `pub(crate) async fn thread_start(` |
| `submit_turn` | `resolved_alias_native` | `codex-rs/app-server/src/request_processors/turn_processor.rs` — `pub(crate) async fn turn_start(` |
| `dispatch_tool` | `owner_boundary` | `codex-rs/app-server/src/request_processors/turn_processor.rs` — `pub(crate) async fn turn_start(` |
| `observe_delivery` | `owner_boundary` | `codex-rs/app-server/src/request_processors/turn_processor.rs` — `pub(crate) async fn turn_start(` |

Remaining repository implementation gaps:

- current runtime.codex exact-head, deterministic synthetic-merge, focused product fault-matrix, and product E2E evidence are pending for this composed candidate
- Qualify the actual Core, API, extension API and Memory extension owners at the combined source. The thirteen new source-defined regressions are required members of the complete compiled inventories, not replacements for those inventories.
- Supply the selected model role with a verified exact tokenizer artifact and matching final-payload serializer/profile. The current byte-count estimator cannot provide ExactTokenizerV2, and the hosted configuration observation alone is not a complete ContextModelProfileV2.
- The concrete exact-tokenizer artifact adapter admits the pinned MiniLM retrieval-encoder role on Linux x86_64. The selected hosted generation model requires its own matching qualified tokenizer and final serializer before composing a hosted Context model profile.
- Execute the complete Core inventory in default and hia-native modes and the extension-api inventory in its existing default mode on the final combined tree. The repository validator retains these additional owners, requires native arithmetic-policy admission, and compares every executed JUnit identity against the freshly compiled inventory. Its Python controller regressions do not replace actual Rust consumer execution.

External evidence gates:

- independently operated final-use authority endpoint, signer-key custody, pathname plus connected-peer socket identity, trusted time/revocation distribution, and external anti-rollback recovery for replay/epoch state
- authenticated target-host Agentd/App Server process, generation and socket identity
- real model/provider terminal stream observation under the selected target deployment
- delegated external-tool terminal observation and acknowledgement-loss qualification
- independent policy/evidence for resolving or quarantining indeterminate effects when ephemeral App Server history is unavailable; no unauthenticated manual release
- independent acceptance, activation/canary, promotion and release

## 6. `inference.control`

The same single-writer DurableInferenceControl journal owns legacy records and native hosted request identity, local in-flight slot reservations, dispatch bindings and observations.

The actual Agent-fenced App Server client supplies matching turn observations through a trusted in-process port. Missing tokens remain null; uncertain execution holds its local slot. This is not provider billing or signed remote-worker authority.

| Operation | Class | Owner entrypoint |
|---|---|---|
| `reserve_request` | `owner_native` | `codex-rs/hepta-infer-core/src/native_control.rs` — `pub fn reserve_native(` |
| `schedule` | `owner_native` | `codex-rs/hepta-infer-core/src/native_control.rs` — `pub fn dispatch_native(` |
| `cancel` | `owner_native` | `codex-rs/hepta-infer-core/src/native_control.rs` — `pub fn cancel_native(` |
| `settle` | `owner_native` | `codex-rs/hepta-infer-core/src/native_control.rs` — `pub fn settle_native(` |
| `retain_native_retrieval_selector` | `owner_native` | `codex-rs/hepta-infer-core/src/native_retrieval_selector.rs` — `pub fn retain_native_retrieval_selector(` |
| `current_native_retrieval_assignment_terminal` | `owner_native` | `codex-rs/hepta-infer-core/src/native_retrieval_selector.rs` — `pub fn current_native_retrieval_assignment_terminal(` |
| `begin_neuron_feature` | `owner_native` | `codex-rs/hepta-infer-core/src/neuron_feature_journal.rs` — `pub fn begin_neuron_feature(` |
| `record_neuron_feature_observation` | `owner_native` | `codex-rs/hepta-infer-core/src/neuron_feature_request_journal.rs` — `pub fn record_neuron_feature_observation(` |
| `read_neuron_feature_record` | `owner_native` | `codex-rs/hepta-infer-core/src/neuron_feature_readback.rs` — `pub fn neuron_feature_record<Q:` |

Remaining repository implementation gaps:

- Connect economically meaningful quota and hardware-capacity authorities; the shipped native policy reserves only local in-flight run slots.
- Implement authenticated recovery of actual provider terminal/usage observations after process loss; reopening a dispatched run conservatively holds capacity and never replays it.
- Add bounded archival/retention under the same journal owner; the current 64 MiB journal rejects further appends without truncating acknowledged history.

External evidence gates:

- real provider deployment and crash/cancellation acceptance
- real economic quota/capacity authority integration
- authenticated remote-worker transport if a separate process is introduced

## 7. `inference.worker`

Owns live provider client handles; persistent request/slot/observation facts remain in the inference.control journal. App Server owns ephemeral thread execution; artifact/cache owners retain model bytes.

The hosted native-app-server profile observes real matching turn events; the local manifest driver remains injected and does not prove physical weights/device behavior.

| Operation | Class | Owner entrypoint |
|---|---|---|
| `load_model` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/model_worker.rs` — `pub fn load_model(` |
| `run` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/native_run_control.rs` — `pub async fn run(` |
| `unload` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/model_worker.rs` — `pub fn unload_model(` |
| `retained_retrieval_outcome_relation` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/native_retrieval_durable_learning.rs` — `pub async fn retained_retrieval_outcome_relation(` |
| `run_intelligence_with_retrieval_durable_learning` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs` — `pub async fn run_intelligence_with_retrieval_durable_learning(` |
| `acquire_neuron_feature_grant_v2` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/final_use_feature_grant_v2.rs` — `pub async fn acquire_neuron_feature_v2(` |
| `run_authorized_neuron_feature_v2` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs` — `pub fn run_authorized_feature_v2<` |
| `recover_neuron_feature_v2` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs` — `pub fn recover_neuron_feature_v2(` |
| `load_sequence_reader_artifact` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/sequence_reader_artifact_v1.rs` — `pub fn load(` |
| `bootstrap_sequence_reader_runtime` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/sequence_reader_runtime_v1.rs` — `pub fn bootstrap(` |
| `bind_sequence_reader_provider` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs` — `pub fn bind(` |
| `run_existing_sequence_reader` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/sequence_reader_host_v2.rs` — `pub async fn run_existing(` |
| `dispatch_prepared_cell_sequence` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs` — `pub async fn dispatch_prepared_cell<` |
| `recover_cell_sequence` | `owner_native` | `codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs` — `pub fn recover_cell_step<` |

Remaining repository implementation gaps:

- The bounded local CPU Sequence Reader now binds actual selected artifact bytes and the running executable, but isolated worker deployment and independent current model provenance, device and memory-grant authority remain required before claiming isolated local inference.
- Implement trusted provider reconciliation for dispatch-unknown/reopened runs and later missing token usage; do not infer zero usage or safe replay from transport loss.
- Compose the opt-in Sequence Reader and staged Cell bridge with the ordinary Agentd run lifecycle and real current principal/purpose, source, Cell/Circuit lease, reservation/assignment and eventual token-settlement owners; the new plan and host APIs do not establish those authorities.
- Qualify the independent issuer, stable request-to-acquisition-file custody and original two-WAL reconciliation on the actual target process lifecycle; same-process fixture reopening and a software CPU profile are not deployed-process or hardware attestation.
- Implement a local model driver that acquires and proves actual weights, device and memory grants before claiming isolated local inference.

External evidence gates:

- identified real weights/tokenizer/runtime/device
- isolated deployed worker process and authenticated control channel
- OOM/device-reset/load-kill target qualification

## 8. `automation.taskflow`

Owns durable legacy and Calendar V2 schedule revisions, deterministic occurrence identity, claim, TaskFlow run/step orchestration, provider-attempt/reconciliation evidence, and terminal occurrence projection without owning downstream domain effects.

Agentd observes the existing App Server persisted-turn terminal state for Codex activity; registered external effect owners supply their own terminal/reconciliation receipts through the final-use-authorized durable step seam.

| Operation | Class | Owner entrypoint |
|---|---|---|
| `register_schedule` | `owner_native` | `codex-rs/hepta-automation/src/schedule_v2.rs` — `pub async fn create_calendar_task_v2(` |
| `materialize_due` | `owner_native` | `codex-rs/hepta-automation/src/scheduler.rs` — `pub async fn tick(` |
| `claim_occurrence` | `owner_native` | `codex-rs/hepta-automation/src/lifecycle.rs` — `pub async fn materialize_occurrence(` |
| `execute_step` | `owner_native` | `codex-rs/hepta-automation/src/authorized_effect.rs` — `pub async fn execute_authorized_taskflow_effect` |

External evidence gates:

- selected-host Agentd/App Server execution receipt for the composed durable causal path
- independently provisioned FinalUseAuthority signer/verifying-key/revocation-head configuration plus a concrete attested downstream effect provider and trusted terminal/reconciliation evidence for every activated external effect
- real IANA timezone-profile provenance/tzdb refresh plus DST and multi-scheduler target qualification
- independent acceptance, activation, promotion and release evidence

## 9. `channel.matrix`

Owns Matrix ingress projection, sync frontier, dispatch ledger, outbox, and transaction identities.

A homeserver event observation settles send terminality; App Server turn completion and HTTP acceptance cannot substitute.

| Operation | Class | Owner entrypoint |
|---|---|---|
| `admit_event` | `owner_native` | `codex-rs/hepta-matrixd/src/runtime.rs` — `pub async fn process_event(` |
| `prepare_send` | `owner_native` | `codex-rs/hepta-matrix-sdk/src/outbound_v2/mod.rs` — `pub async fn dispatch_outbox_once<` |
| `observe_send` | `owner_native` | `codex-rs/hepta-matrix-sdk/src/sync.rs` — `pub async fn commit_response(` |

Remaining repository implementation gaps:

- Integrate any new send-observer state with the existing MatrixDurableStore transaction identity; the component alone is not a second durable sender.

External evidence gates:

- real enrolled homeserver/user/device/encryption identity
- live sync and send transport callsites
- rate-limit/reconnect/redaction/restore target qualification

## 10. `browser.servo`

Owns in-process profile/session/page/operation state around an injected browser driver; raw credentials remain external references.

The driver must supply process, page, action, and reconciliation observations; unit tests use deterministic fake drivers.

| Operation | Class | Owner entrypoint |
|---|---|---|
| `open_profile` | `owner_boundary` | `apps/hepta-browser/src/runtime.js` — `async openProfile(` |
| `observe_page` | `owner_boundary` | `apps/hepta-browser/src/runtime.js` — `async observePage(` |
| `navigate_or_act` | `owner_boundary` | `apps/hepta-browser/src/runtime.js` — `async navigateOrAct(` |

External evidence gates:

- reproducible Servo binary and patch digest
- OS sandbox/profile/credential/network enforcement
- real navigation/download/business terminal observation

## 11. `ui.control`

Owns presentation/session state and pending request identities only; backend modules retain authority and durable facts.

The authenticated backend observation establishes terminal state; local acknowledgement or disconnect never does.

| Operation | Class | Owner entrypoint |
|---|---|---|
| `read_view` | `owner_boundary` | `apps/hepta-control-ui/src/runtime-client.js` — `readView()` |
| `submit_request` | `owner_boundary` | `apps/hepta-control-ui/src/runtime-client.js` — `async submitRequest(` |
| `request_stop` | `owner_boundary` | `apps/hepta-control-ui/src/runtime-client.js` — `async requestStop(` |

External evidence gates:

- selected Web framework/build artifact and browser support matrix
- deployed authentication/CSP/CSRF/WebSocket topology
- end-to-end accessibility and backend deployment qualification

## 12. `ui.native`

Owns shell/window/session state and opaque platform references; domain facts and secrets remain with their owners.

The backend, platform permission adapter, and updater each supply their own observations; the shell cannot self-issue success.

| Operation | Class | Owner entrypoint |
|---|---|---|
| `connect_runtime` | `owner_boundary` | `apps/hepta-native/src/shell-runtime.js` — `async connectRuntime(` |
| `render_runtime_view` | `owner_boundary` | `apps/hepta-native/src/shell-runtime.js` — `renderRuntimeView(` |
| `request_platform_capability` | `owner_boundary` | `apps/hepta-native/src/shell-runtime.js` — `async requestPlatformCapability(` |
| `apply_shell_update` | `owner_boundary` | `apps/hepta-native/src/shell-runtime.js` — `async applyShellUpdate(` |

External evidence gates:

- selected native framework and supported platform matrix
- real code signing/notarization/keychain and updater trust roots
- packaged crash/restart/accessibility/update rollback qualification

## 13. Cross-module acceptance boundary

All 94 operations require an owner entrypoint, build target and test path. Owner entrypoints remain inside owner roots; delegated callees name their real owner. Exact-head and deterministic synthetic-merge validation must agree with all eleven maps and generated projections.

Repository source closure does not self-issue real model/provider execution, Servo or Matrix effects, deployed Web/native artifacts, target-host measurements, hardware evidence, external-owner consent, independent acceptance, selection, promotion or release.
