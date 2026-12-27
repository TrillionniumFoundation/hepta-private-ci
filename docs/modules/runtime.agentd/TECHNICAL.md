# runtime.agentd technical development guide

Current executable behavior, component owners and implementation gaps: [Lane B native host](../../readiness/LANE_B_NATIVE_HOST.md).

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `runtime.agentd`

**Owner:** `agent-runtime`

**Deputy:** `runtime-control`

**Lifecycle:** `existing`

**Source status:** `existing_bound`

**Bootstrap work package:** `P0.8B-READINESS`

This stable document is the implementation guide for `runtime.agentd`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Compose one agent runtime as a thin lifecycle host and never become a product-domain store.

The primary owner `agent-runtime` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `runtime-control` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `composition`, kind `daemon`, state model `ephemeral` and architecture role `execution_plant` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `codex-rs/hepta-agentd`

Existing declared roots at this exact source snapshot:

- `codex-rs/hepta-agentd`

Non-authoritative implementation evidence roots:

- `codex-rs/hepta-agentd`

Declared roots not yet present:

None.

`existing_bound` is a source-location fact: the declared roots exist. The source and test references below identify what can be inspected and invoked; only exact-candidate execution receipts establish that the checks passed. This status does not establish runtime composition, operator acceptance, selection, promotion or release. Any source move updates `MODULES.json`, `SOURCE_BINDINGS.json` and this guide together.

### Native source and scope

The daemon-owned run lifecycle is implemented by [codex-rs/hepta-agentd/src/lane_b_runtime.rs](../../../codex-rs/hepta-agentd/src/lane_b_runtime.rs), held by [codex-rs/hepta-agentd/src/state.rs](../../../codex-rs/hepta-agentd/src/state.rs), dispatched through [codex-rs/hepta-agentd/src/state_control.rs](../../../codex-rs/hepta-agentd/src/state_control.rs), and consumed through the typed [codex-rs/hepta-agentd/src/client.rs](../../../codex-rs/hepta-agentd/src/client.rs). The additive local protocol advertises `run.lifecycle/1.1` before clients use these methods. The explicit durable cognitive writer seam remains [codex-rs/hepta-agentd/src/production_writer_host.rs](../../../codex-rs/hepta-agentd/src/production_writer_host.rs); it is not installed by normal daemon startup. These are source navigation bindings, not proof that a canonical product caller supplies every authoritative run identity or that deployment qualification has passed. Read the [current native implementation](../../../qualification/module-execution-dossiers/detail/runtime.agentd.md#8-current-native-implementation) alongside the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.agentd.md).

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `runtime.supervisor`
- `runtime.codex`

Authoritative write domains:

- `runtime_health_observation`

Explicitly denied capabilities:

- `product_domain_durable_fact`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

Integration priority is the existing authenticated Objective ingress through
bounded Memory/Context preparation, the Codex execution spine and original terminal
observation. Exercise cancellation and restart on that same path. Keep Encoder,
Memory Cell, inference and learning construction in their named owners; new
features must not add another durable product store or independent execution loop
to this lifecycle host. See the [global delivery order](../../DEVELOPMENT.md#19-delivery-roadmap).

The bounded components are:

- `bootstrap and configuration loader`
- `supervision loop`
- `daemon-owned bounded run lifecycle coordinator`
- `local typed control protocol and client`
- `durable state projection`
- `readiness, bounded drain and shutdown controller`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

On Unix, the [Agentd control accept path](../../../codex-rs/hepta-agentd/src/control.rs)
verifies the connected user's kernel credentials before allocating a connection
permit or reading control frames. Socket path permissions protect rendezvous;
they do not replace that peer check. This describes the current Unix call path,
not a qualified Windows control transport.

The default daemon in `codex-rs/hepta-agentd/src/runtime.rs` supervises its tasks through the existing `RuntimeTasks` host. The composition registers required tasks and invokes the automation-owned constructor; adding a normal optional task no longer adds a central completion enum or cleanup branch. Optional failure invokes its owner-local quarantine callback, while a failed quarantine, writer error or generation fence stops the host. Retirement uses cooperative cancellation and acknowledged owner cleanup, not a timeout relabeled as success.

Typed owner attachments in `AgentdState` remain explicit fields. `RuntimeTasks` does not load plugins, issue authority, select topology, migrate a schema or hand off a durable writer. The typed runtime catalog and the standalone Supervisor module-lifecycle source are not evidence that default Agentd implements arbitrary live topology replacement. Canonical intelligence uses the existing authenticated `ObjectiveStart` control ingress with a bounded runner and a host-owned seven-owner invocation provider. The daemon advertises `intelligence.canonical_v1` only when both are installed and the selected serving profile accepts the attached intuition host. Production requires a product-ready intuition host; explicit Development/Test profiles retain their hostless compatibility. This advertises configuration support, not current request authority or execution qualification. A runner by itself advertises nothing, compatibility `RunStart` remains distinct, and unsigned evaluation input remains rejected.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

### Native HOS2 observation and original-owner Notes composition

[`AgentdHos2Device::read_usage(request_id)`](../../../codex-rs/hepta-agentd/src/hos2_device.rs)
reads the bootstrap's existing observe handle once. Its nonzero request ID
correlates the bounded HOS2 response without consuming the original delivery
sequence. The adapter validates the response identity, revision and single-CPU
accounting fields. `observer_space_id` identifies the observer's CapSpace,
rather than the controlled resource's stable object identity. A read revision
can become the CAS expectation for a newly prepared `install_request`; it does
not settle an existing operation. Lowering a cap preserves consumed CPU time.
Transport failure returns an error without retry or a substitute snapshot.

[`ProductionNotesTarget`](../../../codex-rs/hepta-memory/src/production_notes.rs)
receives `trill.notes.replace.v1` through the original FinalUse outbox path.
The target identity selects
`trill.notes:{session_instance}:{task_id}:{incarnation}`. Before an effect, the
original owner checks the raw request bytes, operation identity, destination,
semantic and scope digests, and the revision-bound predecessor. The target
adds neither an issuer nor a durable writer. The shared request fixture is
[`notes-target-v1.json`](../../../codex-rs/hepta-memory/tests/fixtures/notes-target-v1.json).

On Linux, the trusted parent supplies an unnamed `UnixDatagram::pair` to the
existing [Session handoff](../../../codex-rs/hepta-agentd/src/notes_bootstrap.rs).
The current offer and registration ACK use **schema 2**. The offer carries
exactly two `SCM_RIGHTS` descriptors: an unnamed stream for effects and an
unnamed datagram for recovery. The receiver checks socket domain/type,
anonymous addresses, strict bounded JSON, the initial task ID and the derived
destination, and receives descriptors with `MSG_CMSG_CLOEXEC`. Rejected frames
close all received descriptors. The previous single-descriptor offer is not
the current protocol.

`AgentdProductionOperationRuntimeConfig::with_notes_from_session` validates
the original unregistered recovered writer before adding Notes alongside the
existing primary target and grant provider. Owner validation, receipt and acknowledgement share the original two-second
handoff deadline. Direct embeddings use
`attach_notes_from_session` for the first target, or
`attach_additional_notes_from_session` to preserve an existing provider; these
consume and return the original host and the fixed Notes identity. A second
offer cannot replace the target. An `attached` ACK establishes this explicit
composition; subsequent startup, current-cut publication and live-authority
checks can still refuse installation.

The effect stream and recovery datagram retain distinct roles. Ambiguous
effect exchange never authorizes replay; recovery observes the original
operation through its separate channel. Matching visible text, application
restart or timeout is not a durable source outcome. The original writer owns
terminal publication and retirement after the corresponding current checks.
Application pixels and document crash durability require their own evidence.

Host integrations should use the protected factory described in
[`PRODUCTION_COMPOSITION.md`](../../../codex-rs/hepta-agentd/PRODUCTION_COMPOSITION.md)
and the existing
[`FINAL_USE_ISSUER_PORT.md`](../../../codex-rs/hepta-agentd/FINAL_USE_ISSUER_PORT.md).
The factory requires the independently authenticated current cut, the original
live writer authority/verifier, protected FinalUse clock and external frontier,
pinned issuer trust and revocations, and an authenticated issuer descriptor.
It also requires the explicit checkpoint publisher and a positive ACK deadline
of at most five seconds. The post-recovery cut is acknowledged through that
same writer before both configuration handles are installed. Successful
attachment returns the optional Notes identity and an Objective sender bound
to the same writer and checkpoint. A local digest, fixture signer, ordinary
control request or environment selector cannot provide those host inputs.

The current [HOS2 tests](../../../codex-rs/hepta-agentd/src/hos2_device_tests.rs),
[Notes handoff tests](../../../codex-rs/hepta-agentd/src/notes_bootstrap_tests.rs)
and [composition tests](../../../codex-rs/hepta-agentd/src/production_composition_tests.rs)
cover their source contracts. Their presence is not a native-host pass receipt.
Owning-package execution, real Session/Notes handoff and deployment authority
remain separately observable qualifications.

#### Original intent and private-channel boundaries

Native HOS2 observation additionally requires the trusted bootstrap bytes and
its explicitly supplied process-bound `File`. Discovery alone supplies neither
that capability nor a writer, issuer, CLI role loader or execution qualification.
The recovered owner's original K-to-D admission, FinalUse entry, source terminal
publication and retirement still govern an install prepared from an observation.

For Notes, `notes_operation_intent` creates an authority-free intent. The original
writer prepares it with `prepare_operation(intent, NOTES_REPLACE_TOPIC_V1,
raw_json)`; the existing host dispatches the named destination with its injected
grant provider. The scope digest binds UTF-8
`trill.notes.scope.v1\0{session_instance}\0{task_id_decimal}\0{incarnation}`.
The predecessor digest binds UTF-8
`trill.notes.predecessor.v1\0{session_instance}\0{task_id_decimal}\0{incarnation}\0{expected_revision_decimal}`.
Here `\0` means one zero byte. Neither digest is evidence that an earlier effect
completed. The application performs its revision comparison and mutation on its
own GUI thread; an applied ACK establishes that model mutation. The original
writer subsequently publishes the durable source outcome. Presentation and
application-document crash durability remain separate qualification obligations.
The raw fixture must match the companion OS `tests/ui/notes-target-v1.json`.

The direct effect-only embedding remains explicit:
`AgentdNotesChannel::from_private_channel` accepts only an unnamed inherited
stream, and `attach_notes_target(...).await` first checks the recovered mutation
capability and live verifier. `attach_additional_notes_target` and the runtime's
`with_additional_target` retain the existing provider and writer. A direct stream
cannot supply independent recovery or metadata retirement. Those require
`from_private_channels`/`attach_notes_recoverable_target` or the two-descriptor
Session handoff. An HOS2 target still requires its genuine native file and sealed
bootstrap page; a Notes socket cannot replace them.

The earlier hand-written `configure_notes` example illustrated recovery,
explicit channel construction, operation configuration and `run` using the
embedding's existing `Arg0DispatchPaths`. Those input obligations remain, but it
must not be copied as a substitute for the protected factory's current checkpoint
publisher, bounded ACK, exact writer binding and returned Objective sender.
The current factory contract above is the complete protected composition. The
ordinary CLI has no arbitrary Notes grant-provider loader. Fixture signers and a
standalone OS Session do not register a production writer or manufacture those
inputs. The separate `attach_production_notes_host` entry accepts
`AgentdProductionNotesHostInputs`, recovers the exact original writer, attaches
the actual Session Notes target as its sole primary target, validates the
configuration and installs both host handles together. Its return value is the
Notes identity; it does not return an Objective sender or itself manufacture an
independent checkpoint publisher. Its failure path closes the newly opened host.
Do not conflate that narrower constructor with `attach_production_operation_host`
or treat successful source construction as complete deployment qualification.

[`AgentdNotesChannel`](../../../codex-rs/hepta-agentd/src/notes_channel.rs)
retains the synchronous exchange inside the original active FinalUse dispatch
lifetime. One two-second deadline covers its length prefix, request and response.
It bounds transport waiting; it does not cancel a scheduler or a synchronous
verifier. An ambiguous exchange permanently disables the effect stream.
Concurrent entry is refused and provides no proof of non-application. Recovery
has its own inherited datagram capability, with no reference to the effect
stream. It accepts only observation, terminal-ACK and read-only document/previous
receipt actions, correlates the complete original identity and payload, and
bounds both waiting and unrelated replies. A timeout on that lane does not reopen
the effect stream. Reconnection requires explicit trusted bootstrap and the
original owner's recovery decision.

The injected `AgentdUnixFinalUseGrantProvider` transports the exact binding over
an independently authenticated descriptor; it holds no signing key. The host's
blocking-worker permit lasts until the synchronous provider returns even if its
awaiting task is cancelled. Production FinalUse construction requires the
original bounded issuer-key set and revocations, protected `AuthorityClock`, and
independent `AuthorityFrontierStore`. The compatibility test constructor's system
clock and lack of an external rollback oracle are not evidence of those inputs.
The existing Notes dispatch still supplies `SignedFinalUseGrant` to `claim`.
A mandatory three-role control profile therefore still refuses that legacy entry
with `ControlRequired` before nonce/revocation mutation; these APIs do not invent
a controlled envelope or silently choose another policy. Managed owners also
require the concrete compatible target entry and the original bound Current
checkpoint barrier; they do not delegate effect entry to an overridable adapter.

#### Durable receipt recovery and exact metadata retirement

Recovery observes the original operation and payload without acquiring a new
grant or redispatching. Unknown or absent receipts remain unresolved. An applied
receipt is checked against the immutable outbox before the existing writer
commits its terminal event under current lease and predecessor checks. Its full
receipt remains in the typed `production_terminal_observation` envelope, binding
destination, operation, payload and historical observation digest. A recovered
owner does not relabel that historical observation as its own dispatch.

[`retire_notes_receipt`](../../../codex-rs/hepta-memory/src/production_notes_owner.rs)
keeps the complete lease, event, outbox and operation-history verification in the
same transaction that reads the receipt. Removing a redundant earlier full scan
does not remove that verification. The unmanaged compatibility branch rolls back
its read transaction and repeats live authority checks after all SQLite awaits,
immediately before the synchronous metadata-only target call.

The managed branch instead holds the original lock-only `BEGIN IMMEDIATE`
checkpoint barrier through bound-owner publication and the typed synchronous
ACK. It verifies the current lease in that transaction, binds the event to the
exact destination/semantic/payload tuple, checks the committed receipt and any
retained retirement ACK, acknowledges the original bound owner, then repeats the
live check immediately before the target call. The returned ACK must match the
opaque permit. It performs actual rollback before acknowledging SQL settlement
and recording application retirement. Failure or cancellation cannot convert an
unsettled transaction into a completed publication; cancellation while awaiting
settlement fences the owner. This barrier never upgrades itself to another writer.

A lost metadata ACK cannot erase the committed source result. The application
retains its receipt until it accepts the exact ACK; reconciliation may retry that
metadata operation. It does not roll back the document or authorize another
mutation. Fair reconciliation and other destination owners remain independent.
The existing tests require actual recovered SQLite state, the original FinalUse
entry and real socketpairs, including refusal before entry, durable publication
after ACK, and no effect replay after ACK loss.

From `codex-rs`, the retained focused selections are:

```sh
just test -p codex-hepta-memory production_notes
just test -p codex-hepta-agentd notes_
```

The original Linux host fixture lives under
`runtime::hos2_recovery_tests::notes_tests`; selecting only the Bazel
`runtime::tests::qualification_` namespace does not execute it. Record actual
candidate test names and results, including skips, separately. These commands and
source obligations are not native pass receipts or production issuers.

#### Session ownership and companion qualification

The trusted parent retains its end of `UnixDatagram::pair` and may pass the other
as stdin to a trusted absolute `trill-session --notes-bootstrap-stdin` executable.
The initial Notes task is task 1. The parent keeps and reaps that Session through
its own lifecycle. If destination composition or later runtime startup fails, it
shuts down/reaps its child while preserving the source owner's uncertainty and
recovery rules; a local `attached` ACK does not establish an effect, readiness or
a durable outcome. A second offer cannot replace the target.

The schema-2 offer/ACK fixture is
`codex-rs/hepta-agentd/tests/fixtures/notes-bootstrap-v2.json`. The retained V1
fixture provides no fallback. The original two-second deadline covers validation,
receipt and acknowledgement of the handoff. The companion contract additionally
requires Session to close both aliases and reap its initial Notes child after a
lost ACK. Such cleanup does not prove that a possibly entered effect was absent.
Ordinary Session IPC must not export the private endpoints.

The retained ignored real-UI qualification uses an owned isolated display and
absolute companion paths tied to the candidate:

```sh
TRILL_NOTES_PROBE_ISOLATED=1 \
HEPTA_NOTES_SESSION_BIN=/absolute/pinned-os-build/trill-session \
HEPTA_NOTES_QUALIFICATION_OUTPUT=/absolute/owned-results/notes-owner-ui.json \
just test -p codex-hepta-agentd notes_actual_ui_original_owner_roundtrip --run-ignored only
```

`trill-app-window` must be beside that Session binary. The original qualification
contract requires a fresh private runtime directory, removal of inherited monitor
selectors, a ten-second read-only readiness wait for the same Session/task,
incarnation, parent ACK and first layout, and a two-second/64-KiB bound per snapshot
exchange. The readiness wait does not extend the effect deadline. Record both
executable hashes and the observed first-layout time; clean up only that fixture's
child/process group. Missing isolation or binaries must fail the selected check,
not select an ambient desktop. The output must keep production authority, pixels
and native-kernel qualification false. This guide retains those checks as explicit
companion obligations; source preservation alone does not establish their execution.

### Multiscale DecisionCell integration target

Compose cells through existing organ/Neuron/inference owners, not one service or database per node. Preserve cancellation, bounded task lifetime, generation fencing and terminal reconciliation. Attach the same product decision path rather than extending several bespoke main-loop branches per new backend.

Compose the evolved TaskFlow owner, event ingress and existing cell/organ ports. Calendar wake-up and direct-event admission remain distinct; no fake occurrences or standalone duplicate runtime. See the
[Neural Circuit execution contract](../automation.taskflow/TECHNICAL.md#41-neural-circuit-target-and-legacy-boundary).

Required targeted tests: optional organ outage, task retirement, in-flight unknown effects and no duplicate executor.

The shared contract and record design are in
[DecisionCell mechanics](../../learning/NEURAL_BIOMIMICRY_SPEC.md);
[organ composition](../../cns/TECHNICAL.md) defines the stable outer boundary.
This target does not change the current native implementation, source status or
product/activation evidence recorded below. No existing wire version is redefined.

### Independent workspaces with authorized shared experience

A common Nervous System means reusable knowledge/parameters and coordinated
collection, not one mutable context. Agentd owns each Agent's current objective,
session linkage, workspace handle, live Circuit identity and lifecycle. Keep file
writes, credentials, environment, sockets, Cell hidden state, KV/context caches,
execution leases and in-flight effects in their existing private owner boundaries.
A directory layout is not sufficient isolation: bind canonical workspace/project
and base revision, handle symlink/path substitution, protect shared caches and
separate process-wide mutable state. Shared physical serving is allowed only with
per-request scoped state and tested cleanup; replicas do not grant cross-access.

The context compiler selects an allowed projection of shared Memory for this run.
No publication is broadcast into all sessions, and another Agent's objective or
prose cannot become a system instruction. Explicit handoff carries bounded typed
source references and task-state facts, not the sender's full private context or
credential-bearing environment. An authorized patch/artifact is transferred with
its base/lease/predecessor through the owning workflow, never by editing a peer's
working directory. Worktrees alone do not isolate writable repo metadata or caches.

Load a coherent immutable common/domain/Agent parameter bundle per admitted run.
Each Agent retains its own recurrent/adaptation state. Training jobs use isolated
candidate workspaces and cannot mutate active shared tensors or optimizer state.
Adoption waits for the existing snapshot/lifecycle boundary with state/cache/
calibration compatibility; a stale actor is logged or readmitted, never relabelled
as the current policy. Private adapters cannot enter common training by default.

An Agent generation is not a Memory shard's durable identity. On shutdown/retirement,
reconcile outstanding contributions and preserve owner-routable source IDs; move
responsibility only through a fenced owner handoff. Offline source/permission state
cannot silently renew on restart. Existing source and wire APIs are unchanged by
this target. [HNMF](../../hnmf/TECHNICAL.md) owns contribution/learning semantics;
[causal evaluation](../../learning/CAUSAL_LONGITUDINAL_SPEC.md) owns clean-Agent tests.

### Same-host shared Replay composition

[AgentdSharedReplayHostV1](../../../codex-rs/hepta-agentd/src/shared_terminal_cell.rs)
consumes existing Memory, ledger and artifact owners. It binds Replay to the
consumer/workspace/parameter scope, and binds each training decision to the exact
owner/Memory/revision support rather than equal text. Train, load and prediction
revalidate source use and frozen ledger. Load/prediction also check the supplied
artifact-owner registry and exact bytes. The embedding owner must supply the
current registry; this candidate API does not mint signed production CURRENT.

The integration test uses separate source/receiver stores and covers no sharing,
Recall-only, Replay-only, both, altered bytes/targets/workspaces, independent
artifact revocation and support withdrawal after loading. This is an owner-path
behavioral test, not a real-task transfer study, process-isolation proof or
production Laya service. Selected model state and effect authority are unchanged.

## 5. Contracts, ports and compatibility

Produced contracts:

- `CodexContextAttachmentV1`
- `DomainRead::runtime_health_observationV1`
- `ModulePort::runtime.agentd::browser.servo`
- `ModulePort::runtime.agentd::channel.matrix`
- `ModulePort::runtime.agentd::ui.control`
- `ModulePort::runtime.agentd::ui.native`

Consumed contracts:

- `DomainRead::agent_lifecycleV1`
- `DomainRead::fleet_registryV1`
- `DomainRead::release_selectionV1`
- `DomainRead::runtime_instance_projectionV1`
- `DomainRead::thread_sessionV1`
- `IntelligenceHostEnvelopeV1`
- `ModulePort::runtime.codex::runtime.agentd`
- `ModulePort::runtime.supervisor::runtime.agentd`

Critical protocol schemas:

- `AgentRunSnapshot` / `AgentContextAttachment` / `AgentRunReceipt` on the local `run.lifecycle/1.1` capability. These are Agentd-local transport types and do not replace canonical cross-module contracts such as `RunStartSnapshotV1`.

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

Rust types and canonical JSON represent identical semantics. Tests cover round trips, maximum bounds, missing fields, unknown fields, invalid enums, canonical ordering and digest stability. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

- `runtime_health_observation`

Read-only data dependencies:

- `agent_lifecycle`
- `fleet_registry`
- `release_selection`
- `runtime_instance_projection`
- `thread_session`

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

`AgentdState` owns exactly one mutex-protected `AgentRunCoordinator` for the process generation. Its active-run ceiling is the supervisor/Fleet `ResourceBudget.max_concurrent_turns` for this Agent (within the supported local bound), and it retains at most 1024 records until the terminal consumer explicitly releases a closed record. The coordinator freezes request/objective/body/artifact digests together with authority epoch and deadline; context attachment must repeat that complete tuple exactly. Attachment and dispatch re-check the deadline, cancellation records a bounded reason, and the runtime monitor continuously advances deadlines. Post-dispatch cancellation has a 3-second acknowledgement deadline; if no terminal owner observation arrives, the run becomes `Indeterminate`. Terminal observations preserve the dispatch-boundary distinction, and `RunReleaseClosed` removes a closed record only with its exact expected revision. Existing identical operations are idempotent; reused identities with changed semantics conflict.

The run map is intentionally ephemeral and is not a second durable execution ledger. After process loss an external durable execution owner may supply the exact prior snapshot/revision/context/receipt identity through the recovery method; Agentd rehydrates it only as `Indeterminate`. No restart path may infer completion or redispatch from an absent local record.

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

### Durable run-start projection

The daemon coordinator exposes the owner-internal `start_revalidated_run_start` bridge for a `RunStartRecordV1` that has already been revalidated by the product owner against current trust. The bridge fixes the durable-owner → daemon-owner mapping: `admission.admitted_source_digest` is the runtime request identity, and objective/body/artifact/authority/generation/fence/deadline are copied from the durable record. `ExplicitAbstain` is terminal at objective admission and is never inserted as an executable run. A retained journal record is not, by itself, proof that its signer remains current; raw-record authentication is intentionally outside this bridge.

### Protected host observation

The registered host service produces each v1 observation through
`DeploymentFinalUseIssuer::with_live_lease` in
`codex-rs/hepta-agentd/src/deployment_issuer_root.rs`. It reads the configured
original lease, rejects a cloned revision that differs from the pinned revision,
and enters the same verifier's dispatch boundary. The callback retains that
fence while reading the revocation head and sampling the final clock projection.

`HostAuthorityService::observe` also checks the registered principal and
requires the observed head epoch to equal the lease epoch. The post-I/O time
must be at least the lease's issue time and strictly before its expiry.
A refused observation emits no response prefix. The code performs no additional
clock-writing verification after producing the projection. The current
`serve_until` deadline still limits the original connection lifetime; a new
observation cannot renew it.

The original v1 wire remains an observation protocol. Consumers still require
their separately authenticated frontier and writer recovery inputs.
The unit cases
`observation_discards_a_lease_expiring_during_io_or_a_different_epoch`,
`deployment_live_observation_uses_the_original_revision_revocation_and_expiry_checks`
and
`deployment_live_observation_cannot_use_an_older_clone_for_a_requested_new_revision`
cover post-I/O expiry, epoch, revocation and concurrent revision changes.
The existing explicit root peer fixture selects a two-second lease with
`HEPTA_SERVICE_EXPECT_EXPIRED_FEED`, waits three seconds, and requires both a
closed observation stream and an original FinalUse denial. Its execution
requires the existing privileged fixture environment.

### Canonical retained writer registration

The canonical issuer also has an explicit trusted-root writer registration API.
It requires a separate original lease whose operation is
`runtime.agentd.production_writer`; a per-effect FinalUse lease is rejected.
The exact Agent, spawn, owner epoch, original local lease identity/generation
and complete registry lease are signed in the shared typed domain. The original
issuer counter is durably reserved before signing, and the complete proof is
retained in that same issuer state before return. Expiry during either durable
write refuses publication without refunding the sequence. Repeated exact
registration returns the retained proof; different registration cannot overwrite
it. This stage supplies no peer signing RPC, automatic renewal, genesis or cut.
The original registry's global revision remains observation metadata: unrelated
lease changes advance it without invalidating the exact registered writer lease.

The registration type remains the shared
`HostAuthorityWriterRegistration` in
[`root_writer_registration.rs`](../../../codex-rs/hepta-agentd/src/root_writer_registration.rs).
Its serialized fields do not authenticate their own source. The retained-proof
reader requires its caller's original live lease fence; receiving a signature
does not activate the current Root session or its independent FinalUse owners.

### Explicit writer registration and V2 observation service

The root0600 service configuration can optionally register `writer`, with the
exact `HostAuthorityWriterRegistration` fields. The explicit administrator command
`hepta-authority-host register-writer --config /protected/service.json` installs
that new original writer lease in the existing protected registry and retains the
proof using the same canonical issuer. An existing different lease or proof is
refused. `serve-session` only opens this registration; absent proof/lease or a
mismatched Agent/spawn refuses startup. It never invokes registration itself.

On the observation stream, `runtime.authority.writer_authorization.v1` returns
that exact retained proof; it does not sign or spend another sequence.
`runtime.authority.observation.v2` returns the shared V2 DTO, including the exact
original writer lease, its digest and original registry global revision. Both
operations hold the original writer lease dispatch fence through local reads and
the final post-I/O clock observation. They share the original 16KiB bound; an
oversized complete head is refused without truncation. V1 remains available.

The retained proof is an observation of the registered writer identity. The
current shared receiver types, full UID/GID process verification and absolute
service deadline remain in force. The privileged source controls select this
path with `HEPTA_SERVICE_WRITER_PROOF`; their presence is not an execution result.

### Original Root observation and retained writer clients

`AgentdRootAuthoritySession` is the Linux client for the original Root's
closed observation V2 and retained writer authorization V1 protocols. The
shared `authority_host_wire` types define the signing bytes and complete proof.
The client creates no issuer, registration, signing key, writer ledger or
recovery genesis.

The trusted launcher supplies the connected observation stream, a pre-held
Root pidfd, exact PID/boot ID/process-start identity, and
`AgentdRootWriterTrust`. Trust includes the canonical issuer public key and
ID, registered agent and spawn generation, owner epoch, local lease ID and
generation, and the complete original `AuthorityLease`. Production bootstrap
accepts these values from the original sealed handoff, verifies actual process
credentials and fixed private paths, and pins every lane to the same Root.
These are not caller-selected replacements for the Root registration.

`connect` requires the actual peer to have UID 0, a request timeout no greater
than 500 ms and a remaining stream lifetime no greater than 300 seconds. It
reads the retained proof on the original stream, then uses observation V2.
Strict verification checks the domain-separated Ed25519 signature, complete
original lease and registration fields. The `ProductionAuthorityLease` carries
the SHA-256 of the complete canonical signed proof, the verified lowercase
signature text as its opaque token, and the original expiry rounded down to
Unix seconds. `from_verified_parts` checks shape only; the retained verifier
supplies current authority evidence.

The production receive path connects all five original lanes before requesting
an observation: observation, issuer, checkpoint, Device frontier and Notes
frontier. This preserves the server's original acceptance barrier. It then
checks the retained proof and exact captured revocation head, obtains the
protected checkpoint inputs, and independently opens the original Device and
Notes `FinalUseAuthority` owners with the session's clock. Each owner retains
its own state directory and fixed external frontier; sharing the canonical
issuer key does not merge the two journals.

`activate_final_use_owners` synchronizes and reads back the exact heads of
clones of those same owners before enabling the writer verifier. The runtime
must receive those original owners, the original authority and verifier, and
its independently retained Current checkpoint receipt. Sender verification
also checks the registered local lease ID, generation and spawn generation.
The operational session, observation worker and outstanding consumer-sync job
retain the same registered writer `Arc<File>`; read-only clock and verifier
clones do not become another owner of that file.

Pure currentness checks use full original authority equality, the retained
pidfd and the memory/BOOTTIME cache. They do not perform a network request or a
durable consumer callback. The 500 ms freshness window starts before the
observation request. Elapsed time is rounded up and cannot exceed the Root's
durable clock ceiling. Identity or proof mismatch, non-overlapping clock
rollback, stale evidence, peer death and uncertain exchange fence the session.
The current cache preserves the maximum observed clock watermark across
overlapping readers and detects a complete revocation update that crosses a
read. It does not renew the enclosing absolute stream lifetime.

Unrelated registry changes may increase the global revision; they cannot
replace the fixed lease or proof. Revocation revisions cannot regress, equal
revisions require the complete same head, and increasing revisions cannot
remove revoked IDs. A changed head pauses public currentness while each
original consumer persists the update through its own frontier and reads the
exact head back. Only completion of the whole barrier can publish the new
currentness. An unchanged-head refresh does not write consumer storage.

A timeout or session drop fences public authority and stops the observation
worker. It does not roll back a blocking persistence call already in progress.
Such a call may finish after timeout, and its already-started consumer-sync
loop may still perform later owner operations; the retained writer file and
consumer owners remain held until that blocking work exits. A late completion
cannot clear the session's fence. No cancellation result should be interpreted
as proof that all durable writes were absent.

The shared protected issuer lane separately supports typed Objective signing,
text signing/lookup and FinalUse issuance under its original process and
deadline checks. These operations do not turn observation or a historical
receipt into fresh FinalUse authority. A successful client constructor also
does not prove that the Root deployment, Current cut, physical attachment or
Notes storage is ready.

### Original consumer frontier client

`RootFinalUseFrontierClient` implements the original consumer's external
`AuthorityFrontierStore` over one connected Root channel. It fixes the owner
at construction, verifies UID 0 and the exact Root process against its
pre-held pidfd, and accepts bounded timeout and lifetime settings. Device and
Notes use distinct clients and stores even when their canonical issuer is the
same.

The closed wire supports only load and compare-and-swap. Frames use a
four-byte big-endian length and a 16 KiB bound; requests select the closed load
or compare-and-swap operation and carry checked nonzero increasing IDs. Replies
must echo the exact request ID and schema. The response DTO has no separate
operation-echo field: the client checks the result against its retained request
mode, and compare-and-swap accepts success only for the exact proposed next
frontier. A conflict response to a load is unavailable, not a successful read.
A complete authenticated conflict is an explicit conflict and leaves the
channel usable. A missing acknowledgement, partial or malformed frame,
unknown reply, timeout, dead peer or exhausted request counter makes the
channel permanently unavailable. It has no reset, initializer, owner override,
automatic retry or reconnect operation. Concurrent use is refused before
interleaving a second frame.

The client is called at the original synchronous store boundary. It is not
called from the pure clock or retained-verifier callback. The production
receive path loads each captured frontier before opening that consumer's
original local journal; a changed frontier is refused, rather than used to
create a replacement recovery state.

The source controls cover closed decoding, proof identity and signature
conversion, framing and cancellation, retained process identity, clock and
revocation rules, consumer-head synchronization and writer-file custody.
Synthetic keys and same-UID socket fixtures do not qualify an installed Root
service or a complete Device/Notes deployment. The presence and preservation
of these controls is not a claim that they were executed during history
integration.

The original receiver now also retains explicit publication and historical-read
connection slots after the same final consumer admission. These slots do not
create a new FinalUse owner, issuer, grant or replacement session. The current
feed implementation is split into
[`root_authority_session_feed.rs`](../../../codex-rs/hepta-agentd/src/root_authority_session_feed.rs);
its consumer synchronization holds the same writer-file custody until the real
blocking job exits. The source names above retain protocol and qualification
obligations; they are not a new installed-Root or platform execution receipt.

## 8. Failure semantics, recovery and rollback

Run deadlines remain live after admission: expiration before dispatch becomes a local terminal cancellation; expiration after dispatch moves the run to `Cancelling` and still requires owner terminal observation. Shutdown closes new admission before teardown, converts pre-dispatch work to local cancellation, moves dispatched work to cancelling, and keeps the control path running for a bounded drain. After the drain deadline, unresolved dispatched/cancelling work becomes `Indeterminate`; a second bounded reconciliation window accepts exact terminal observations. If uncertainty remains, shutdown reports recovery-required rather than fabricating success/failure.

Recovery after process loss is explicit and non-authoritative: a durable external owner must provide the exact prior operation identity, and the new Agentd process can only rehydrate it as `Indeterminate`; the recovery API cannot redispatch. The local control server also distinguishes saturation from disappearance by returning a typed overload/retry frame instead of dropping the connection. `run.lifecycle/1.1` adds explicit closed-record release and exposes the pending cancellation-ack deadline in receipts so callers can reconcile rather than guess.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

## 9. Security, privacy and threat controls

Owned threat entries:

None.

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.agentd.md) specifies this module's algorithm, pilot ceilings and capacity fixtures. Those target ceilings are not measurements and must not be reported as enforcement of an unimplemented API. Current native limits belong to [codex-rs/hepta-agentd/src/production_writer_host.rs](../../../codex-rs/hepta-agentd/src/production_writer_host.rs) and the linked implementation components.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host.

## 11. Observability and operations

codex-hepta-agentd starts from AgentdConfig::from_process_environment; the optional --authbus-trust-file is protected host configuration. `HEPTA_COGNITIVE_RETRIEVAL_MODE` selects one startup profile, installed once in the process state before the control server is composed:

| Environment value | Per-request retrieval behavior |
| --- | --- |
| Absent, empty, or `compatibility` | Preserve the existing owner-ranked delivery and optional pinned ranker without an HNMF context. |
| `shadow` | Validate the current HNMF context and evaluate its assignment while retaining the compatibility item ordering and optional pinned ranker. |
| `canary` | Apply HNMF selection when the request ID is divisible by `COGNITIVE_RETRIEVAL_CANARY_DENOMINATOR = 16`; use the same observation-only path for other request IDs. |
| `required` or the existing `hnmf-required` alias | Apply the validated HNMF selection for every request. |

Every non-compatibility profile requires an externally composed `CurrentMemoryRetrievalContext`. Unknown values, a missing required context, or a context attached to the compatibility profile are rejected. The ordinary binary does not manufacture a current context. Canary routing is deterministic request-ID partitioning; no randomized allocation or measured efficacy is established by that rule.

Given the same admitted owner snapshot and ranker, a successful observation-only read keeps compatibility's returned items and ordering. Its HNMF learning assignment records an empty `delivered_candidates`, `context_exposed = false`, no `published_context_digest`, no HNMF-attributed downstream policy digest, and `ProbabilityQ32::ONE` for that non-delivery observation. The existing sole `LedgerWriter` remains the append boundary. The apply path continues to record the exact selected candidates actually delivered and the actual response digest. Observation receipts still bind the evaluated context, so equal returned items do not imply byte-identical full response receipts.

The exported [`ProductMemoryRetrievalContextV1`](../../../codex-rs/hepta-agentd/src/cognitive_retrieval_provider.rs) requires an explicit authoritative delegate both at construction and when recovering a [`MemoryRetrievalContextSnapshotV1`](../../../codex-rs/hepta-agentd/src/cognitive_retrieval_provider.rs). It exports typed local state for host-managed persistence and writes no file itself. Snapshot digests provide local integrity and revisions provide local compare-and-swap fencing; neither authenticates an imported snapshot or independently prevents rollback. Each read calls the delegate outside the local state lock, then checks the exact context and generation identity, unchanged local revision and digest, and the original `[issued_at_unix_ms, expires_at_unix_ms)` interval again. Recovery preserves the original lease. Delegate errors, expiry during the delegate call, and concurrent local rotation or revocation remain failures.

The existing authenticated wrapper, complete owner cut, final-use revalidation, bounded context, and current ranker checks remain in place for these profiles. The [provider lease fixtures](../../../codex-rs/hepta-agentd/src/cognitive_retrieval_provider_tests.rs) and [real learning-writer fixtures](../../../codex-rs/hepta-agentd/src/cognitive_context_modes_tests.rs) identify normal source checks; their presence does not establish platform execution, activation, or efficacy.

The supervisor supplies the owner identity/generation and existing memory store. Stop new admissions before owner drain; an App Server interruption acknowledgement alone is not terminal task completion.
The local control capability endpoint advertises the additive run lifecycle surface. SIGINT, SIGTERM, and supervisor Draining close run admission before teardown; terminal observation remains possible during the bounded drain/reconciliation window. An App Server interruption acknowledgement alone is never terminal task completion.

Current operating and state-format references:

- [codex-rs/hepta-agentd/src/main.rs](../../../codex-rs/hepta-agentd/src/main.rs).
- [codex-rs/hepta-agentd/src/config.rs](../../../codex-rs/hepta-agentd/src/config.rs).
- [codex-rs/hepta-agentd/AUTHBUS_TEXT.md](../../../codex-rs/hepta-agentd/AUTHBUS_TEXT.md).
- [docs/readiness/LANE_B_NATIVE_HOST.md](../../readiness/LANE_B_NATIVE_HOST.md).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Current focused test sources (source references, not pass receipts):

- [codex-rs/hepta-agentd/src/lane_b_runtime_tests.rs](../../../codex-rs/hepta-agentd/src/lane_b_runtime_tests.rs) covers complete frozen-tuple binding, post-admission deadlines, reasoned cancellation, drain and explicit indeterminate recovery.
- [codex-rs/hepta-agentd/src/state_isolation_tests.rs](../../../codex-rs/hepta-agentd/src/state_isolation_tests.rs) exercises the lifecycle methods through the real daemon control dispatch and verifies capability advertisement and terminal reconciliation during drain.
- [codex-rs/hepta-agentd/src/runtime_tests.rs](../../../codex-rs/hepta-agentd/src/runtime_tests.rs) verifies that bounded shutdown keeps reconciliation live until terminal observation.
- [codex-rs/hepta-agentd/src/cognitive_context_tests.rs](../../../codex-rs/hepta-agentd/src/cognitive_context_tests.rs); named case: `context_reads_real_owner_content_and_removes_committed_tombstones`.
- [codex-rs/hepta-agentd/src/authbus_dispatch_tests.rs](../../../codex-rs/hepta-agentd/src/authbus_dispatch_tests.rs); named case: `lost_queue_reply_recovers_from_sqlite_using_lookup_only_and_exact_receipt`.

In `codex-rs`, run `just test -p codex-hepta-agentd`. The command is a test invocation, not a stored result. Inspect the exact-candidate output for passes, failures and skips. The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.agentd.md) separately labels target acceptance designs.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

## 13. Implementation sequence and work packages

Applicable work packages:

- `MEM-READ-1-SNAPSHOT-PORT` (co-owned `cognitive.read` final-use integration)
- `P0.8B-READINESS`
- `P0.8D-VERTICAL-SLICE`

The bootstrap package is `P0.8B-READINESS`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. Later planned packages may remain without invalidating documentation closure.

## 14. Activation, compatibility and retirement

Activation composes a named product caller through registered ports and verifies authority, configuration, resource and failure behavior. Shadow and qualification callers are not production callers. Source-complete modules remain inactive until activation predecessors and evidence gates pass.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition requires a named caller. Qualification requires current exact-candidate evidence. Acceptance, selection, promotion and release are separate externally governed states.

For `runtime.agentd`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `P0.8B-READINESS`

- State: `source_implemented_execution_pending`; priority: `1`; parallel class: `contract_coordinated`.
- Owner/deputy: `runtime-control` / `fleet-runtime`.
- Allowed write paths:
- `codex-rs/hepta-supervisor/**`
- `codex-rs/hepta-agentd/**`
- Development predecessors:
- `P0.8A-AST-RATCHET`
- `P0.7A-RUNTIME-BOOTSTRAP`
- Activation predecessors:
- `P0.8A-AST-RATCHET`
- `P0.7A-RUNTIME-BOOTSTRAP`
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

#### `P0.8D-VERTICAL-SLICE`

- State: `source_implemented_execution_pending`; priority: `1`; parallel class: `contract_coordinated`.
- Owner/deputy: `agent-runtime` / `runtime-control`.
- Allowed write paths:
- `codex-rs/hepta-agentd/**`
- `qa/vertical-slice/**`
- Development predecessors:
- `P0.7D-FAULT-MATRIX`
- `P0.8C-RESOURCE-BUDGETS`
- `P0.8B-READINESS`
- Activation predecessors:
- `P0.7D-FAULT-MATRIX`
- `P0.8C-RESOURCE-BUDGETS`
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

The canonical readiness overlay binds `runtime.agentd` to primary lane `LANE-B-RUNTIME`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)
- [`RDY-EMB`](../../readiness/EMBODIED_RUNTIME_EXECUTION.md)
- [`RDY-ASM`](../../readiness/EXTERNAL_SYSTEM_ASSIMILATION.md)

Owned readiness protocols:

- None.

Consumed readiness protocols:

- `CapabilityBoundaryV1`
- `MigrationPlanV1`
- `ParallelLaneEnvelopeV1`
- `ServiceGraphV1`

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

### Readiness implementation work packages

The following additional work packages are source-planning envelopes introduced by the readiness overlay; they do not imply implementation or activation:

- `ASM-2-DEBIAN-BRIDGE-SANDBOX`
- `ASM-3-STATE-MIGRATION-QUALIFICATION`
- `EMB-2-REFLEX-MOTOR-ACTUATION`

### Default lifecycle composition and retirement

The default `runtime.rs` path registers long-lived components through the existing `RuntimeTasks` host. Required component exit, generation fencing and rejected quarantine remain host-fatal; an optional scheduler failure removes its owner-local routes while unrelated App Server traffic remains available. Service retirement uses a child cancellation token, owner drain acknowledgement and a monotone service generation. Ordinary host shutdown must not permanently retire the durable timer. The real-process regression is `codex-rs/hepta-agentd/tests/optional_module_restart.rs`; shutdown outcome regressions are in `tests/runtime_shutdown_outcomes.rs`. These tests do not establish general dynamic code loading or authorize writer transfer.

A configured canonical caller routes authenticated `ObjectiveStart` through the runner and a host-owned invocation provider, then retains the exact prepared envelope in the existing Agentd run/context lifecycle. Capability advertisement checks the same immutable serving-profile host requirement used by admission and recovery. Production without a product-ready intuition host is not advertised; explicit Development/Test compatibility is preserved. Bare compositions without the runner/provider pair do not advertise `intelligence.canonical_v1`, and compatibility `RunStart` is never counted as canonical execution. Every actual request still performs current trust, fence, qualification and deadline checks. Real provider dispatch, durable product Decision/Outcome recovery and target-host qualification remain separate boundaries.

## 17. Source implementation receipt

This receipt records repository source bindings for the current documentation candidate. It is navigation evidence only; it does not claim product composition, deployment, or external effect authority.

| Operation | Native symbol | Source path | Tests |
|---|---|---|---|
| `compose_runtime` | `pub fn compose_runtime(` | `codex-rs/hepta-agentd/src/lane_b_runtime.rs` | `codex-rs/hepta-agentd/src/lane_b_runtime_tests.rs` |
| `start_run` | `pub fn start_run(` | `codex-rs/hepta-agentd/src/lane_b_runtime.rs` | `codex-rs/hepta-agentd/src/lane_b_runtime_tests.rs` |
| `cancel_run` | `pub fn cancel_run(` | `codex-rs/hepta-agentd/src/lane_b_runtime.rs` | `codex-rs/hepta-agentd/src/lane_b_runtime_tests.rs` |
| `attach_context` | `pub fn attach_context(` | `codex-rs/hepta-agentd/src/lane_b_runtime.rs` | `codex-rs/hepta-agentd/src/lane_b_runtime_tests.rs` |

- Source identity: `sourceBase` is recorded in `IMPLEMENTATION_MAP.json`.
- Exact module-local source/test provenance is recorded as `currentSourceEvidence` and is verified by the Agentd process qualification workflow; the legacy repository-wide `sourceBase` remains a separate common baseline until the repository-wide migration.
- Consumer callsites and durable owner stores remain an explicit follow-up when not listed above.
- Production implementation, runtime composition, independent acceptance, activation, and release remain false until their separate evidence gates pass.

### Exact Objective publication history

The schema-2 `ObjectiveAdmission` query reads publication metadata from the
original Objective journal owner using the retained signed request and optional
caller-retained sequence/chain anchor. A published result describes durable
publication; current runtime admission and external effects remain separate.
Unknown reasons are finite and must not trigger blind resubmission, recovery
or historical run restart. The query performs no journal append or replay
advance. See the [history reader](../../../codex-rs/hepta-agentd/src/objective_history.rs),
[client reconciliation](../../../codex-rs/hepta-agentd/src/objective_client.rs)
and [history tests](../../../codex-rs/hepta-agentd/src/objective_history_tests.rs).
