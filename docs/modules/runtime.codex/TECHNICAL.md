# runtime.codex technical development guide

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `runtime.codex`

**Owner:** `codex-integration`

**Deputy:** `agent-runtime`

**Lifecycle:** `existing`

**Source status:** `existing_bound`

**Bootstrap work package:** `P0.7B-B1B-MODEL-BOUNDARY`

This stable document is the implementation guide for `runtime.codex`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Integrate Hepta contracts with the sole Codex thread, turn, model and tool execution spine.

The primary owner `codex-integration` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `agent-runtime` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `execution`, kind `adapter`, state model `stateful` and architecture role `execution_plant` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `codex-rs/codex-app-server`
- `codex-rs/hepta-codex-adapter`
- `codex-rs/agent-graph-store`
- `codex-rs/app-server-client`
- `codex-rs/app-server-protocol`
- `codex-rs/core-api`
- `codex-rs/exec`
- `codex-rs/ext/agent`
- `codex-rs/ext/git-attribution`
- `codex-rs/ext/items`
- `codex-rs/ext/queue`
- `codex-rs/history`
- `codex-rs/rollout`
- `codex-rs/thread-store`
- `codex-rs/app-server-protocol-noop-macros`
- `codex-rs/app-server/tests/common`
- `codex-rs/async-utils`
- `codex-rs/codex-backend-openapi-models`
- `codex-rs/collaboration-mode-templates`
- `codex-rs/core/tests/common`
- `codex-rs/diagnostics`
- `codex-rs/exec-server/tests/support`
- `codex-rs/file-watcher`
- `codex-rs/http-client`
- `codex-rs/install-context`
- `codex-rs/mcp-server/tests/common`
- `codex-rs/otel`
- `codex-rs/process-hardening`
- `codex-rs/terminal-detection`
- `codex-rs/uds`
- `codex-rs/utils/cache`
- `codex-rs/utils/path-uri`
- `codex-rs/utils/pty`
- `codex-rs/utils/redacted-string`
- `codex-rs/utils/rustls-provider`
- `codex-rs/utils/sandbox-summary`
- `codex-rs/utils/string`
- `codex-rs/utils/template`
- `codex-rs/utils/yaml`
- `codex-rs/websocket-client`

Existing declared roots at this exact source snapshot:

- `codex-rs/codex-app-server`
- `codex-rs/hepta-codex-adapter`
- `codex-rs/agent-graph-store`
- `codex-rs/app-server-client`
- `codex-rs/app-server-protocol`
- `codex-rs/core-api`
- `codex-rs/exec`
- `codex-rs/ext/agent`
- `codex-rs/ext/git-attribution`
- `codex-rs/ext/items`
- `codex-rs/ext/queue`
- `codex-rs/history`
- `codex-rs/rollout`
- `codex-rs/thread-store`
- `codex-rs/app-server-protocol-noop-macros`
- `codex-rs/app-server/tests/common`
- `codex-rs/async-utils`
- `codex-rs/codex-backend-openapi-models`
- `codex-rs/collaboration-mode-templates`
- `codex-rs/core/tests/common`
- `codex-rs/diagnostics`
- `codex-rs/exec-server/tests/support`
- `codex-rs/file-watcher`
- `codex-rs/http-client`
- `codex-rs/install-context`
- `codex-rs/mcp-server/tests/common`
- `codex-rs/otel`
- `codex-rs/process-hardening`
- `codex-rs/terminal-detection`
- `codex-rs/uds`
- `codex-rs/utils/cache`
- `codex-rs/utils/path-uri`
- `codex-rs/utils/pty`
- `codex-rs/utils/redacted-string`
- `codex-rs/utils/rustls-provider`
- `codex-rs/utils/sandbox-summary`
- `codex-rs/utils/string`
- `codex-rs/utils/template`
- `codex-rs/utils/yaml`
- `codex-rs/websocket-client`

Non-authoritative implementation evidence roots:

None.

Declared roots not yet present:

None.

`existing_bound` is a source-location fact: the declared roots exist. The source and test references below identify what can be inspected and invoked; only exact-candidate execution receipts establish that the checks passed. This status does not establish runtime composition, operator acceptance, selection, promotion or release. Any source move updates `MODULES.json`, `SOURCE_BINDINGS.json` and this guide together.

### Product compatibility and thread-session source responsibility

These package bindings make the existing execution and compatibility responsibilities explicit. The source owner is `codex-integration`, with `agent-runtime` as deputy. Source maintenance retains the existing App Server/Core thread owner and the original effect-owner boundaries.

| Package root | Existing responsibility | Source entry |
|---|---|---|
| `codex-rs/agent-graph-store` | Storage-neutral parent/child thread topology; LocalAgentGraphStore forwards to the supplied StateRuntime. | [src/local.rs](../../../codex-rs/agent-graph-store/src/local.rs) |
| `codex-rs/app-server-client` | Starts the in-process AppServer, routes typed requests/events, and owns bounded shutdown of its worker. | [src/lib.rs](../../../codex-rs/app-server-client/src/lib.rs) |
| `codex-rs/app-server-protocol` | Defines the product JSON-RPC requests, notifications, thread history projection and generated export surfaces. | [src/lib.rs](../../../codex-rs/app-server-protocol/src/lib.rs) |
| `codex-rs/core-api` | Public facade exporting actual Core thread manager, turn input and environment handles. | [src/lib.rs](../../../codex-rs/core-api/src/lib.rs) |
| `codex-rs/exec` | Real non-interactive Codex/JSONL client entry with AppServer request/event processing. | [src/lib.rs](../../../codex-rs/exec/src/lib.rs) |
| `codex-rs/ext/agent` | AgentRunner starts resolved agent invocations using the owning ThreadManager's forked threads. | [src/lib.rs](../../../codex-rs/ext/agent/src/lib.rs) |
| `codex-rs/ext/git-attribution` | Registers contributor instructions for agent-created commits and pull requests. | [src/lib.rs](../../../codex-rs/ext/git-attribution/src/lib.rs) |
| `codex-rs/ext/items` | Typed extension-owned display envelopes transported through Core lifecycle events. | [src/lib.rs](../../../codex-rs/ext/items/src/lib.rs) |
| `codex-rs/ext/queue` | Registers durable caller-owned user-message queue and idle dispatch contributor. | [src/lib.rs](../../../codex-rs/ext/queue/src/lib.rs) |
| `codex-rs/history` | Model-history and persisted rollout types, recovery bindings and resumed-session metadata. | [src/lib.rs](../../../codex-rs/history/src/lib.rs) |
| `codex-rs/rollout` | Canonical session rollout recording, discovery and compression; history decoding, metadata reconciliation and explicit Memory delegation. | [src/lib.rs](../../../codex-rs/rollout/src/lib.rs) |
| `codex-rs/thread-store` | ThreadStore/QueueStore interfaces and implementations; existing Codex thread, project and section organization through StateRuntime. | [src/lib.rs](../../../codex-rs/thread-store/src/lib.rs) |

The App Server client accepts existing runtime/configuration/state handles and forwards generic requests. Its transitional `legacy_core::config::edit` re-export remains a delegated configuration compatibility surface. Maintenance of this facade does not transfer the configuration, account, filesystem or tool effect owner. The default in-process event queue and `RemoteAppServerClient::connect` remain unbounded; the separate bounded-events constructor does not qualify every caller. Source registration therefore does not close the bounded-resource acceptance requirement.

App Server protocol and extension event envelopes are product compatibility schemas. The `v2/hepta.rs` DTOs represent externally owned evidence; thread-history helpers project supplied rollout records in memory. The executable `src/precomputed_exports.rs` export path writes generated files under the requested output directory and remains an explicit generation/delivery responsibility. DTO maintenance does not grant the represented endpoint effect or extend the transport-neutral `platform.wire` contract.

Thread topology, model history, rollout persistence and user-message queue lifecycle retain the existing `thread_session` owner. In [queue service](../../../codex-rs/ext/queue/src/service.rs), dispatch-completion deletion requires durable Core turn admission or the exact persisted-rollout join; explicit user delete and cancel are separate operations. Their original ordering and guards remain required. The git-attribution extension contributes instructions, while repository effects remain in the existing authorized tool path.

SQLite has distinct roles in this path. [Thread-history projection](../../../codex-rs/thread-store/src/local/thread_history.rs) advances projected rows and their JSONL checkpoint together. [Paginated thread metadata](../../../codex-rs/thread-store/src/local/update_thread_metadata.rs) is authoritative in SQLite and stops before the legacy SessionMeta compatibility path. These existing semantics and recovery formats remain unchanged; source maintenance does not transfer the SQLite substrate or turn all database contents into a disposable cache.

ThreadStore also performs existing Codex project and section organization, including roots and metadata CRUD, through the supplied StateRuntime. The [project implementation](../../../codex-rs/thread-store/src/local/projects.rs) retains those delegated writes. This maintenance binding grants no new Hepta project writer or additional canonical data authority. Rollout and metadata migration journals remain necessary upgrade and rollback machinery.

The [rollout state adapter](../../../codex-rs/rollout/src/state_db.rs) delegates `mark_thread_memory_mode_polluted` to the existing [MemoriesRuntime](../../../codex-rs/state/src/runtime/memories.rs). That path updates memory-mode state and may enqueue phase-2 consolidation. It remains an explicit external-owner effect: this source binding does not absorb generated-memory, job or summary authority into `runtime.codex`.

The original `codex-rs/codex-app-server` source alias remains navigation to the existing App Server. Mixed App Server/Core/CLI/TUI and `codex-state` paths require their own explicit namespace or delivery decisions. The separate `codex-rs/app-server-transport` crate retains an open partition: its remote-control enrollment and persisted enablement mutations require a distinct data-owner decision and are not folded into `thread_session`. The historical bootstrap receipt in Section 17 retains its original two-root scope.

These are source-maintenance bindings. Existing implementation-map operations, historical source observations, product caller state, HIA migration status and execution claims retain their separate evidence scopes. The added implementation-map root objects identify the frozen source used for this ownership review; they are not new runtime qualification receipts.

### Exact codex-state source-maintenance partitions

The path-ownership registry assigns the following existing thread, session,
queue, goal and history implementation paths to `codex-integration`, with
`agent-runtime` as deputy. These exact file partitions do not add a whole-crate
Cargo binding or turn the shared SQLite substrate into a product-domain store:

- `codex-rs/state/goals_migrations/0001_thread_goals.sql`
- `codex-rs/state/goals_migrations/0002_thread_goal_continuation_deferrals.sql`
- `codex-rs/state/queue_migrations/0001_queued_items.sql`
- `codex-rs/state/queue_migrations/0002_queued_thread_revisions.sql`
- `codex-rs/state/queue_migrations/0003_queued_client_bindings.sql`
- `codex-rs/state/src/audit.rs`
- `codex-rs/state/src/extract.rs`
- `codex-rs/state/src/model/backfill_state.rs`
- `codex-rs/state/src/model/graph.rs`
- `codex-rs/state/src/model/project.rs`
- `codex-rs/state/src/model/queued_item.rs`
- `codex-rs/state/src/model/rollout_migration_state.rs`
- `codex-rs/state/src/model/thread_goal.rs`
- `codex-rs/state/src/model/thread_metadata.rs`
- `codex-rs/state/src/paths.rs`
- `codex-rs/state/src/runtime/backfill.rs`
- `codex-rs/state/src/runtime/goals.rs`
- `codex-rs/state/src/runtime/projects.rs`
- `codex-rs/state/src/runtime/projects_tests.rs`
- `codex-rs/state/src/runtime/queued_items.rs`
- `codex-rs/state/src/runtime/queued_items_tests.rs`
- `codex-rs/state/src/runtime/rollout_migration.rs`
- `codex-rs/state/src/runtime/test_support.rs`
- `codex-rs/state/src/runtime/thread_section_order.rs`
- `codex-rs/state/src/runtime/thread_section_order_tests.rs`
- `codex-rs/state/src/runtime/thread_sections.rs`
- `codex-rs/state/src/runtime/thread_sections_tests.rs`
- `codex-rs/state/src/runtime/threads.rs`
- `codex-rs/state/thread_history_migrations/0001_thread_history.sql`
- `codex-rs/state/thread_history_migrations/0002_thread_items_item_type.sql`
- `codex-rs/state/thread_history_migrations/0003_turn_rollout_positions.sql`
- `codex-rs/state/thread_history_migrations/0004_thread_items_updated_at_ordinal.sql`

The read-only audit queries return persisted thread metadata without creating,
migrating or repairing the database. Extraction and backfill retain the existing
rollout-to-thread representation and recovery ordering. The timestamp helper
and test-support file retain their existing filesystem and fixture behavior;
test setup does not confer production authority.

Thread goals, queued items and client bindings, thread topology, and existing
Codex project/section organization continue through the supplied StateRuntime.
The queue's dispatch-completion removal remains conditional on durable Core
turn admission; explicit user deletion and cancellation retain their distinct
original guards. JSONL history projection and its checkpoint remain atomic at
the existing SQLite boundary, while paginated thread metadata retains its
existing SQLite authority. Source maintenance does not recast every SQLite row
as a disposable projection or add a new Hepta project writer.

The listed dedicated goals, queue and thread-history migrations remain ordered
schema resources with their original upgrade lineage. The mixed historical
`codex-rs/state/migrations` chain is not included in this partition and must not
be deleted merely because an entry drops an older table. The generated-memory
and job store, diagnostic logs, remote-control enrollment and enablement,
external-agent configuration import, shared recovery policy and crate-level
composition retain separate ownership decisions. Calls from rollout into the
generated-memory owner remain delegated effects.

The complete `codex-state` member remains partially assigned. Existing canonical
write domains, runtime/writer authority, module source roots, work-package write
permissions and historical qualification receipts are unchanged by these exact
maintenance namespaces.

### Native source and scope

The registered primary source is [codex-rs/hepta-codex-adapter/src/lib.rs](../../../codex-rs/hepta-codex-adapter/src/lib.rs); the current boundary includes `CodexOperationIntent`, `AppServerRequestBinding`, `TerminalOutcome`, `CodexAdapterReceipt`, typed terminal/rejection adapters, and durable thread-read reconciliation. The named product caller is [codex-rs/hepta-infer-worker-host/src/native_app_server.rs](../../../codex-rs/hepta-infer-worker-host/src/native_app_server.rs); final-use authority is obtained through [codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs](../../../codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs); the production CLI composition root is [codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs](../../../codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs); and durable request/reconciliation ownership is in [codex-rs/hepta-infer-core/src/native_control.rs](../../../codex-rs/hepta-infer-core/src/native_control.rs). This is repository-controlled source composition, not proof of target-host provider execution, independent acceptance, activation, promotion, or release. Read the [fault matrix](FAULT_MATRIX.md) and [current native implementation](../../../qualification/module-execution-dossiers/detail/runtime.codex.md#8-current-native-implementation) together.

### Shared library source maintenance and migration scope

These exact roots are maintenance assignments in the existing registry. They do not change durable write domains, effect owners, production composition, default policy or historical qualification. The separate `HIA-DELIVERY-*` work packages remain planned, with `sourceMutationAllowed=false` and no allowed source-write paths. Co-owners coordinate compatibility and eventual qualification; registration does not authorize an implementation change or certify a HIA replacement.

| Exact package root | Existing responsibility | Preserved boundary and remaining work |
|---|---|---|
| `codex-rs/app-server-protocol-noop-macros` | Compile-time empty JsonSchema/TS derives for normal AppServer protocol builds. | Retain separation from actual export-generation features; do not confuse empty derives with runtime experimental API gating. |
| `codex-rs/app-server/tests/common` | Independent AppServer process, model/analytics services, auth and rollout test support. | Retain original mocks, process shutdown, caller identity, independent oracle and test configuration; no production runtime or evidence authority. |
| `codex-rs/async-utils` | Core/session/MCP asynchronous operation and cancellation combinator. | Retain tokio::select simultaneous-ready arbitration and cancellation/output semantics; not a stateless wire type or authority token. |
| `codex-rs/codex-backend-openapi-models` | Existing generated backend request/response DTOs used by the real backend client. | No endpoint writer or generic platform.wire authority is assigned. Original input specification, generator version and reproducible regeneration recipe remain open. |
| `codex-rs/collaboration-mode-templates` | Plan/default Markdown assets injected into real developer instructions. | These are behavior-bearing prompt assets, not disposable UI resources; preserve original instruction priority, content and model consumer semantics. |
| `codex-rs/core/tests/common` | Core integration harness, model responses, subprocesses and temporary test environments. | Keep host-resource isolation and test lifecycle separate from production config or state owners; original assertions, inventory and budgets stay required. |
| `codex-rs/diagnostics` | AppServer/Core process-local gauge registry, lifetime guards and OS process observations. | Mutable gauges and best-effort metrics are not immutable kernel.evidence facts; retain each supported OS observation behavior. |
| `codex-rs/exec-server/tests/support` | Qualification-only construction of an empty EnvironmentManager with the original outbound policy. | This fixture cannot supply production environment authority or certify a real remote endpoint; keep its original explicit factory configuration. |
| `codex-rs/file-watcher` | AppServer filesystem/skill watch subscriptions, identities, coalescing and registration lifetime. | Preserve actual OS notifications, delete/recreate behavior and caller-owned root authorization; notification is not a durable write acknowledgement. |
| `codex-rs/http-client` | Shared Codex HTTP transport, application-selected proxy routes, redirect handling, connection pools and optional cookie state. | Preserve caller credentials/configuration, no-logging request paths, CA policy and established TLS libraries. Higher-level retries remain in codex-client; no new AuthBus or wire authority. |
| `codex-rs/install-context` | Runtime executable/package layout, bundled resources and installation method discovery. | Preserve host paths, OnceLock, environment overrides, optional failures and supported package/update compatibility; engineering and UI review do not transfer runtime authority. |
| `codex-rs/mcp-server/tests/common` | MCP subprocess, model and response integration fixtures. | Preserve actual MCP compatibility controls and isolated process ownership; no production endpoint or authority is created by test support. |
| `codex-rs/otel` | Session telemetry, process metrics, trace context, provider/exporter construction, reload and shutdown. | Retain exporter network effects, configured content/trust boundaries and current provider cleanup. Telemetry does not acquire Evidence or AuthBus durable authority. |
| `codex-rs/process-hardening` | Existing proxy/sandbox startup hardening through OS APIs and environment filtering. | Preserve startup ordering, exit/error behavior and Linux/macOS/BSD effects. The Windows setup is currently an empty TODO; ownership does not certify equivalent Windows protection. |
| `codex-rs/terminal-detection` | Core/login/memories and TUI terminal detection, including tmux/zellij subprocess queries. | UI co-review is required for presentation compatibility; retain environment/process effects and distinguish this from a stateless value library. |
| `codex-rs/uds` | Shared AppServer, Agentd and client local socket creation, connect/accept and peer checks. | Preserve private rendezvous directories, same-user checks and Windows/Unix differences. Agentd co-review does not transfer protocol or persistent facts. |
| `codex-rs/utils/cache` | Core history and media process-local LRU cache with Tokio-aware locking. | Preserve behavior outside an async runtime, cache key and resource lifecycle; cached content is not durable domain authority. |
| `codex-rs/utils/path-uri` | Typed file-URI values, AppServer LegacyAppPathString compatibility and native-path conversions. | Keep lexical operations separate from filesystem resolution; retain non-UTF8/Windows round trips, equality, hash and serde. Platform type review does not redefine canonical Hepta types/wire or grant path access. |
| `codex-rs/utils/pty` | Actual AppServer/Core process spawn, pipe/PTY, signals, output, exit and external driver adapters. | Retain process groups, owner handles, resource release, bounded output and Windows ConPTY behavior. Registration does not broaden command execution authority. |
| `codex-rs/utils/redacted-string` | String wrapper with redacted Debug display and ordinary serde/inner-string access. | Serialization and into_inner still expose the string; this is not a secret store, encryption, zeroization guarantee or Heptabao authority. |
| `codex-rs/utils/rustls-provider` | One-time established rustls provider integration for AppServer, HTTP, API and Exec clients. | Keep an embedding host-selected provider intact and retain the established external cryptographic library; source registration grants no secret or protocol authority. |
| `codex-rs/utils/sandbox-summary` | Human-readable sandbox/permission summaries used by product display and permission instructions. | Keep original policy-to-text conversion and caller-owned permission decisions; a summary never enforces or grants sandbox authority. |
| `codex-rs/utils/string` | Shared Unicode/byte-safe truncation, JSON, UUID, metric-tag and text helpers. | Preserve original error/ordering/truncation and consumer semantics; optional HIA implementations do not establish whole-crate migration or canonical wire authority. |
| `codex-rs/utils/template` | Strict template parsing/interpolation used by prompt assets and login HTML. | Preserve exact parse/render errors and original HIA/native selection. Rendering does not escape content; HTML/prompt trust remains with each caller. |
| `codex-rs/utils/yaml` | Shared YAML 1.2 compatibility parsing and scalar frontmatter extraction for plugin/skill inputs. | Preserve duplicate-key, tag, merge and scalar behavior. Parsed values do not grant plugin trust, canonical wire or secret authority. |
| `codex-rs/websocket-client` | Actual API, remote code-mode and Exec WebSocket connection, stream and sink lifecycle. | Keep the supplied HttpClientFactory and explicit target/proxy TLS mode; network and provider effects remain with their callers. |

These helpers can be consumed by other products. The supplied caller still owns configuration, credentials, content trust, external effects and resource policy. Process-local mutable state and serialized representations do not become new `thread_session`, AuthBus, Evidence, Prompt or Secrets facts through registration. Backend OpenAPI model regeneration remains open until its exact input specification, generator version and reproducible command are established; existing DTO maintenance does not close that gap.

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `platform.wire`
- `kernel.authority`

Authoritative write domains:

- `thread_session`

Explicitly denied capabilities:

- `hepta_domain_implementation_dependency`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

The bounded components are:

- `contract translator`
- `authority verifier`
- `checked effect boundary`
- `terminal observation mapper`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

## 5. Contracts, ports and compatibility

Produced contracts:

- `DomainRead::thread_sessionV1`
- `ModulePort::runtime.codex::automation.taskflow`
- `ModulePort::runtime.codex::runtime.agentd`
- `PromptDeliveryObservationV1`

Consumed contracts:

- `CodexContextAttachmentV1`
- `ContextCompilationReceiptV1`
- `DomainRead::authority_leaseV1`
- `DomainRead::capability_revocationV1`
- `ModulePort::kernel.authority::runtime.codex`
- `ModulePort::platform.wire::runtime.codex`
- `VerifiedUseTokenWitnessV1`

Critical protocol schemas:

- `ContextCompilationReceiptV1`
- `PromptDeliveryObservationV1`

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

Rust types and canonical JSON represent identical semantics. Tests cover round trips, maximum bounds, missing fields, unknown fields, invalid enums, canonical ordering and digest stability. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

- `thread_session`

Read-only data dependencies:

- `authority_lease`
- `capability_revocation`

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

The [current native implementation](../../../qualification/module-execution-dossiers/detail/runtime.codex.md#8-current-native-implementation) identifies the actual state owner, in-memory versus persistent surfaces, and lock/transaction boundary. Use that implementation scope when composing the module; target state-machine operations are identified in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.codex.md).

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

## 8. Failure semantics, recovery and rollback

Use the error/recovery path linked by the [current native implementation](../../../qualification/module-execution-dossiers/detail/runtime.codex.md#8-current-native-implementation) and the explicit [runtime.codex fault matrix](FAULT_MATRIX.md). Completed, failed and interrupted terminal outcomes stay distinct; only explicit pre-admission overload is retry-safe; unknown acknowledgement, transport loss and process-loss ambiguity are reconcile-only and never justify blind replay. The durable native journal and thread-read reconciler are repository source mechanisms, but they do not substitute for target-host provider evidence or an external policy for unresolved indeterminate effects.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

## 9. Security, privacy and threat controls

Owned threat entries:

None.

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.codex.md) specifies this module's algorithm, pilot ceilings and capacity fixtures. Those target ceilings are not measurements and must not be reported as enforcement of an unimplemented API. Current native limits belong to [codex-rs/hepta-codex-adapter/src/lib.rs](../../../codex-rs/hepta-codex-adapter/src/lib.rs) and the linked implementation components.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host.

## 11. Observability and operations

The deployed execution spine is the existing codex-app-server package under codex-rs/app-server. codex-rs/codex-app-server is a source alias, not another binary. Use its registered thread/turn APIs and observe exact admission; hepta-codex-adapter alone neither starts a model nor proves a tool effect.

The named Hepta native inference caller is deliberately **model-only**: the App Server tool planner returns an empty router for the `hepta-infer-worker` client identity before MCP, connector, extension, dynamic-tool or core-tool planning. That deny-only identity can remove capability but never grant it. Any future external tool effect must enter a separately authorized effect-owner path with its own final-use grant, durable operation identity and terminal observer; the `dispatch_tool` source mapping to codex-core is navigation/delegation evidence only and is not proof of an authorized tool effect.

`IMPLEMENTATION_MAP.sourceBase` is historical provenance only. Exact candidate identity is derived from the checked-out Git candidate by `scripts/hepta-lane-b-truth.py verify`, which emits `exactHead` and `exactTree`; the map records this verifier-derived provenance contract instead of attempting to hard-code its own self-referential commit/tree.

Current operating and state-format references:

- [codex-rs/app-server/README.md](../../../codex-rs/app-server/README.md).
- [docs/readiness/LANE_B_RUNTIME_COMPOSITION.md](../../readiness/LANE_B_RUNTIME_COMPOSITION.md).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Current focused test sources (source references, not pass receipts):

- [codex-rs/hepta-codex-adapter/src/lib_tests.rs](../../../codex-rs/hepta-codex-adapter/src/lib_tests.rs): terminal status separation, exact thread/turn/transport correlation, overload classification, and thread-read recovery conflicts.
- [codex-rs/hepta-codex-adapter/src/deadline_digest_tests.rs](../../../codex-rs/hepta-codex-adapter/src/deadline_digest_tests.rs): absolute deadline binding, stable request identity, and late terminal evidence.
- [codex-rs/hepta-infer-core/src/native_control_tests.rs](../../../codex-rs/hepta-infer-core/src/native_control_tests.rs): durable write-ahead, slot retention, pre-effect abort proof, no-replay, and legacy journal safety.
- [codex-rs/hepta-infer-worker-host/src/native_app_server_tests.rs](../../../codex-rs/hepta-infer-worker-host/src/native_app_server_tests.rs): named caller terminal/cancellation/deadline/owner semantics.
- [codex-rs/hepta-infer-worker-host/src/native_run_control_tests.rs](../../../codex-rs/hepta-infer-worker-host/src/native_run_control_tests.rs): reopen/no-replay and explicit pre-start rejection.
- [codex-rs/hepta-infer-worker-host/src/final_use_authorizer_tests.rs](../../../codex-rs/hepta-infer-worker-host/src/final_use_authorizer_tests.rs): signed exact-binding grant, denial, peer identity, and revocation rollback.
- [codex-rs/hepta-agentd/tests/runtime_codex_product_e2e.rs](../../../codex-rs/hepta-agentd/tests/runtime_codex_product_e2e.rs): launches the real Agentd/App Server product process, drives the named runtime.codex caller through a signed final-use grant into a mock Responses transport, and proves one physical provider request plus a durable terminal correlation receipt.

In `codex-rs`, run `just test -p codex-hepta-codex-adapter`. The command is a test invocation, not a stored result. Inspect the exact-candidate output for passes, failures and skips. The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.codex.md) separately labels target acceptance designs.

Behavior changes in these packages retain each package's existing owning tests and actual reverse-consumer checks. Metadata and documentation checks establish ownership and navigation consistency; HIA equivalence, installed-entry behavior and target-platform qualification require their own execution evidence.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

## 13. Implementation sequence and work packages

Applicable work packages:

- `P0.7B-B1B-MODEL-BOUNDARY`

The bootstrap package is `P0.7B-B1B-MODEL-BOUNDARY`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. Later planned packages may remain without invalidating documentation closure.

## 14. Activation, compatibility and retirement

Activation composes a named product caller through registered ports and verifies authority, configuration, resource and failure behavior. Shadow and qualification callers are not production callers. Source-complete modules remain inactive until activation predecessors and evidence gates pass.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition requires a named caller. Qualification requires current exact-candidate evidence. Acceptance, selection, promotion and release are separate externally governed states.

For `runtime.codex`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `P0.7B-B1B-MODEL-BOUNDARY`

- State: `source_implemented_execution_pending`; priority: `1`; parallel class: `contract_coordinated`.
- Owner/deputy: `codex-integration` / `agent-runtime`.
- Allowed write paths:
- `codex-rs/hepta-codex-adapter/**`
- `codex-rs/codex-app-server/**`
- Development predecessors:
- `P0.7B-B0-VERIFIED-USE`
- Activation predecessors:
- `P0.7B-B1A-PROVIDER-BOUNDARY`
- Required deliverables:
- `exact_source_identity`
- `source_inventory`
- `static_verification`
- `focused_tests`
- `package_tests`
- `all_target_check`
- `strict_lint`
- `clean_worktree`
- `exact_head_execution`
- `merge_candidate_execution`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

## 16. V8.2 pre-coding implementation-readiness overlay

The canonical readiness overlay binds `runtime.codex` to primary lane `LANE-B-RUNTIME`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)

Owned readiness protocols:

- None.

Consumed readiness protocols:

- None.

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

### Owner-local cognitive lifecycle boundary

App Server retains compatibility re-exports for the local development lifecycle seam, while lease/witness implementation and tests live in the existing `codex-rs/ext/hepta-memory` owner. Equality of installed cognitive runtime options delegates to `CognitiveRuntime` identity semantics, including exact handle, consumer, enrollment and omission coverage; App Server does not match every domain variant itself. This removes domain branching without introducing a second execution spine, a new store, or new capabilities. Other direct Hepta dependencies remain subject to explicit subsequent boundary review.

## 17. Source implementation receipt

The bootstrap source-location obligation for `runtime.codex` is implemented by work package `P0.7B-B1B-MODEL-BOUNDARY` in:

- `codex-rs/codex-app-server`
- `codex-rs/hepta-codex-adapter`

The designated source gate is `.github/workflows/hepta-consolidated-source.yml`, including closed-world inventory, package tests, all-target compilation, strict Clippy and clean tracked state. A workflow definition or prior run is not a pass receipt for this candidate; exact-head and merge-candidate evidence must match the reviewed head. This source evidence grants no deployment or release authority. It grants no runtime, production-writer, model-provider, external-effect, independent-acceptance, selection, promotion, merge or release authority.
