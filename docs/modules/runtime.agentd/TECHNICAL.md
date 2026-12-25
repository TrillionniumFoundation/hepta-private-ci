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

### Explicit native HOS2 observation

[`AgentdHos2Device::read_usage(request_id)`](../../../codex-rs/hepta-agentd/src/hos2_device.rs)
issues one synchronous read through the bootstrap's existing observe handle.
It requires a nonzero request ID, the explicitly supplied process-bound `File`
and trusted bootstrap bytes. It validates the response identity, revision and
single-CPU accounting fields; discovery data does not grant authority. The request ID correlates this
read and consumes no native delivery sequence. Transport failure returns an
error without retry or a substitute snapshot.

The returned `observer_space_id` identifies the observer's CapSpace, not the
controlled resource's stable object ID. The validated revision can supply the
original `install_request` CAS expectation; it may become stale before dispatch
and cannot establish an existing operation's outcome. Original K↔D admission,
FinalUse authorization, terminal publication and retirement remain with the
same recovered writer. Lowering a cap preserves already-consumed CPU time.

This API adds no CLI startup, native role loader, writer or issuer. Native
composition still requires the original recovered host and external grant
provider. The adapter's protocol tests do not establish native Agentd execution,
production authority or G2 qualification.

### Explicit Notes destination bootstrap

`hepta-memory::ProductionNotesTarget` consumes `trill.notes.replace.v1` through
the existing `ProductionFinalUseOutboxDispatcher`. It owns no signer or durable
store. The application identity selects exactly
`trill.notes:{session_instance}:{task_id}:{incarnation}`. Raw UTF-8 request bytes,
operation identity, destination, semantic digest, scope digest, and the
revision-bound predecessor digest must match the original durable intent before
the first private-channel write. The shared wire fixture is
`codex-rs/hepta-memory/tests/fixtures/notes-target-v1.json`; it must remain
byte-identical to the OS `tests/ui/notes-target-v1.json` fixture.

The existing runtime configuration is the product entry point. A trusted host
embedding supplies all inputs below; this function is a complete composition
example, not a command that can manufacture missing deployment authority:

```rust
use std::os::unix::net::UnixStream;
use std::sync::Arc;
use std::time::Duration;
use codex_hepta_agentd::{AgentdConfig, AgentdError, AgentdFinalUseGrantProvider,
    AgentdNotesChannel, AgentdProductionOperationRuntimeConfig,
    AgentdProductionWriterHost};
use codex_hepta_cognitive_store::{CognitiveRecoveryRequirement,
    ProductionAuthorityLease, ProductionAuthorityVerifier};
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_memory::{NotesTargetIdentity, ProductionNotesTarget};

async fn configure_notes(
    config: AgentdConfig,
    authenticated_recovery: CognitiveRecoveryRequirement<'_>,
    authority: ProductionAuthorityLease,
    verifier: Arc<dyn ProductionAuthorityVerifier>,
    lease_id: String,
    lease_generation: u64,
    final_use: FinalUseAuthority,
    grants: Arc<dyn AgentdFinalUseGrantProvider>,
    identity: NotesTargetIdentity,
    inherited_channel: UnixStream,
    reconcile_interval: Duration,
) -> Result<AgentdConfig, AgentdError> {
    let recovered = Arc::new(AgentdProductionWriterHost::open_with_recovery(
        &config, authenticated_recovery, authority.clone(), verifier.clone(),
        lease_id.clone(), lease_generation,
    ).await?);
    let channel = AgentdNotesChannel::from_private_channel(inherited_channel)?;
    let target = ProductionNotesTarget::new(identity, Arc::new(channel))
        .map_err(AgentdError::Invalid)?;
    let operations = AgentdProductionOperationRuntimeConfig::new(
        authority, verifier, lease_id, lease_generation, final_use,
        Arc::new(target), grants, reconcile_interval,
    );
    config.with_production_writer_host(recovered)?
        .with_production_operations(operations)
}
```

Pass the returned configuration to the existing `codex_hepta_agentd::run`
entry with the host's existing `Arg0DispatchPaths`. Its startup validates that
the operation authority, lease and generation match the exact recovered writer.
This direct-stream composition supplies only the effect channel. Independent
receipt recovery and retirement require the two-descriptor Session handoff
below; a legacy single-stream channel cannot supply that capability.

For a host already dispatching directly through `AgentdProductionWriterHost`,
`attach_notes_target(identity, inherited_channel, final_use, grants).await`
validates the recovered mutation capability and retained live verifier before
attaching this primary destination. A combined HOS2/Notes runtime uses
`AgentdProductionOperationRuntimeConfig::with_additional_target`; it keeps the
same provider and source writer. Name the destination when dispatching through
a host with multiple targets. Registering an HOS2 destination additionally
requires the genuine native process-bound file and sealed HOS2 bootstrap page;
a host socket or application Notes channel cannot supply that capability.

Create an authority-free intent with `notes_operation_intent`, then use the
original writer's `prepare_operation(intent, NOTES_REPLACE_TOPIC_V1, raw_json)`
and the existing host's `dispatch_to_with_grant_provider(destination, receipt)`.
The scope digest is SHA-256 of UTF-8
`trill.notes.scope.v1\0{session_instance}\0{task_id_decimal}\0{incarnation}`.
The mandatory predecessor digest is SHA-256 of UTF-8
`trill.notes.predecessor.v1\0{session_instance}\0{task_id_decimal}\0{incarnation}\0{expected_revision_decimal}`.
Here `\0` denotes one zero byte. Neither value asserts that a preceding
operation completed. The application compares and updates the bound revision
on its GUI thread. A matching applied ACK proves that model mutation; only the
original writer publishes the durable source outcome afterward. Compositor
presentation and crash durability of the application document remain separate
qualification concerns.

Bootstrap must retain one end of an unnamed private socketpair and give only
the peer to the selected Notes process. Path-based sockets are rejected. The
adapter writes within the original FinalUse entry. The current owner retains
the active-dispatch guard until the target future completes, including the
synchronous exchange. Each channel I/O uses the remaining two-second deadline;
this is not a scheduler or authority-verifier cancellation guarantee. An
ambiguous stream is permanently disabled.
Concurrent entry also fails closed; it never proves non-application. Terminal
observation sends only `observe` for the original operation and payload digest.
An absent receipt, matching visible text, application restart, or timeout cannot
be converted to success or to permission to resend. Reconnection requires new
trusted bootstrap and the original owner's recovery decision.

The normal Agentd CLI has no Notes grant-provider loader. In the owning source
roots, `AgentdFinalUseGrantProvider` is an injected production interface. The
explicit Linux `AgentdUnixFinalUseGrantProvider` transports the original binding
over a host-supplied authenticated descriptor; it owns no signing key and adds
no CLI loader. See [the issuer transport contract](../../../codex-rs/hepta-agentd/FINAL_USE_ISSUER_PORT.md).
The host retains one blocking-worker permit until its synchronous provider
returns, even if the awaiting task is cancelled. Concrete fixture signing keys
remain confined to tests. Therefore a
deployment without an independently authenticated recovery cut, live source
authority/verifier, existing FinalUse trust state, real external grant provider,
or private Session channel remains blocked. Production FinalUse construction
uses `FinalUseAuthority::open_state_dir_with_issuer_keys` with the trusted bounded
issuer keyring and revocation head, a deployment-protected `AuthorityClock`, and
an independently retained `AuthorityFrontierStore`. Private issuer-key custody,
the clock and the compare-and-swap frontier still require deployment
qualification. The compatibility `open_state_dir` constructor used by the test
fixture has a system clock and no external rollback oracle; it is not evidence
that those production inputs exist. The standalone OS Session does not
export its private endpoint or register this writer automatically. No default
signer, test issuer, read-only organ, environment switch, or ordinary IPC request
fills those missing capabilities.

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

The current Notes host uses `SignedFinalUseGrant` and the legacy
`FinalUseAuthority::claim` entry. If the authority has a mandatory three-role
`control_profile`, `claim` returns `ControlRequired` before modifying nonce or
revocation state. These Notes APIs do not supply a controlled envelope; they do
not provide mandatory three-role production authorization or fall back to a
weaker policy.

#### Durable receipt recovery and metadata retirement

The V2 bootstrap gives the owner a separate private recovery datagram lane.
An uncertain effect stream remains disabled. Recovery queries the original
operation and payload; it does not acquire a new grant or redispatch the effect.
An unknown or absent receipt stays unresolved. A matching applied receipt is
validated again against the immutable outbox while the existing writer commits
its terminal event under the current lease and predecessor-fence checks.

The complete receipt remains inside the current
`production_terminal_observation` envelope, including destination, operation,
payload and historical observation digest. The fair reconciliation cursor and
the other destination owners retain their existing behavior. Receipt retirement
reads and verifies the original event/outbox/operation chains in one SQLite
snapshot, then repeats the current live-authority check after all database
awaits. Its opaque permit authorizes only an exact metadata ACK. A recovered
owner does not relabel the historical observation as its own dispatch.

A lost metadata ACK does not erase a committed source result. The application
keeps its receipt until it accepts the exact ACK; a later reconciliation pass
may retry that metadata operation. This is neither document rollback nor
permission to repeat a mutation. The independent lane has the same bounded I/O
waiting contract, not a scheduler-level cancellation guarantee.

Targeted qualification commands (from `codex-rs`) are:

```sh
just test -p codex-hepta-memory production_notes
just test -p codex-hepta-agentd notes_
```

The host test uses the actual recovered SQLite writer, existing FinalUse path
and real socketpair with an explicitly synthetic issuer and application model.
It covers original-binding dispatch, durable publication after ACK and no
replay after ACK loss. This is not a production issuer, launched GUI, native
kernel execution, deployment activation or release receipt.

The Linux host fixture is registered under
`runtime::hos2_recovery_tests::notes_tests`. The existing Bazel qualification
runner selects `runtime::tests::qualification_`, which does not select that
module. Its compilation or previous results do not establish Notes host
execution; a result for the explicitly selected Notes host fixture must be
recorded separately.

#### Session-owned descriptor handoff on Linux

The trusted parent can create a private `UnixDatagram::pair`, retain one end,
and give the other as stdin to `trill-session --notes-bootstrap-stdin`. Session
starts only its initial Build Notes task (task id 1) through this mode and sends
one bounded schema-v2 `offer_notes_target` datagram with exactly two
`SCM_RIGHTS` descriptors: the effect stream and the independent recovery
datagram. Ordinary Session IPC never exports these endpoints. The source owner
checks both descriptor types, anonymous addresses, strict schema, incarnation
and derived destination; it receives them with `MSG_CMSG_CLOEXEC`. Every
rejection closes all received descriptors. The shared offer/ACK fixture is
`codex-rs/hepta-agentd/tests/fixtures/notes-bootstrap-v2.json`; the retained V1
fixture does not provide a fallback or establish V2 companion compatibility.

For an existing HOS2 or other primary destination, use the same runtime
configuration and provider. The recovered writer must still be unregistered;
the existing runtime installs the complete configuration exactly once:

```rust
// All authority, recovery and primary-target inputs are already provided by
// trusted host bootstrap; `operations` owns the existing external provider.
let (parent_channel, session_channel) = std::os::unix::net::UnixDatagram::pair()?;
let inherited: std::os::fd::OwnedFd = session_channel.into();
let mut session = std::process::Command::new(session_binary)
    .arg("--notes-bootstrap-stdin")
    .stdin(std::process::Stdio::from(inherited))
    .spawn()?;
let registered = operations.with_notes_from_session(
    &config, recovered_host.as_ref(), parent_channel, notes_final_use,
).await;
let (operations, notes_identity) = match registered {
    Ok(registered) => registered,
    Err(error) => {
        let _ = session.kill();
        let _ = session.wait();
        return Err(error);
    }
};
let config = config.with_production_writer_host(recovered_host)?
    .with_production_operations(operations)?;
// Hand this config to the existing Agentd run entry. Keep/reap `session` in
// the parent lifecycle; use notes_identity.destination_id() in source intents.
```

The supplied executable path must already be the trusted, pinned Session
binary. This API does not discover a program on PATH, install an issuer, start
an alternative daemon, or create a ledger. The complete authority verification
is reused before the handoff and at normal runtime attachment. `attached`
means only that the owner accepted explicit destination composition. It is not
an authority grant, a successful mutation, a running-service readiness token,
or a durable receipt. If runtime startup subsequently fails, the parent shuts
down/reaps its Session and preserves the original owner's recovery rules.

Direct embeddings that already dispatch through the original host can use
`attach_notes_from_session(bootstrap, final_use, grants).await` for the first
destination, or `attach_additional_notes_from_session(bootstrap, final_use).await`
to retain their existing provider. These consume the handoff channel once and return the original host together with the fixed Notes identity.
There is no replacement, second-offer, reconnect or automatic effect replay
path. The source checks the remaining two-second handoff deadline around its bounded
socket operations; synchronous owner verification is not a hard deadline.
The companion protocol requires that a lost ACK cause Session to close its
effect and recovery aliases and reap its own initial Notes child; this cleanup never asserts
that a possibly entered operation was cancelled or did not apply.

An additional ignored qualification test launches the selected real Session
and App binaries through that same parent handoff, uses the existing recovered
SQLite writer and explicitly synthetic test issuer, proves issuer refusal does
not enter Notes, then commits one real Notes replacement. Run only under an
owned isolated Xvfb, with absolute companion paths already tied to the release
candidate:

```sh
TRILL_NOTES_PROBE_ISOLATED=1 \
HEPTA_NOTES_SESSION_BIN=/absolute/pinned-os-build/trill-session \
HEPTA_NOTES_QUALIFICATION_OUTPUT=/absolute/owned-results/notes-owner-ui.json \
just test -p codex-hepta-agentd notes_actual_ui_original_owner_roundtrip --run-ignored only
```

`trill-app-window` must be beside the selected Session binary. The test uses a
fresh private runtime directory, removes inherited Hepta monitor selectors,
and waits up to ten seconds for read-only snapshots to identify the same Session
and initial Build Notes task, running with the same incarnation, the parent's
attachment ACK and the first application layout. Each snapshot exchange has a
two-second I/O deadline and a 64 KiB response bound. This readiness wait occurs
before dispatch and does not extend the Notes effect channel's two-second
deadline or confer authority. It records both executable SHA-256 values and
the observed first-layout timestamp, asks its own Session to cancel/reap the
Notes child, and cleans up its own process group. The output explicitly marks
production authority, pixels and native-kernel qualification false. Missing
display isolation or binaries fail this selected test; the normal suite does
not silently run it against an ambient desktop.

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

### Scope of the retained Root client interfaces

The following named Root and retained-writer interfaces preserve the ordinary814
source contracts. They describe explicitly assembled owner clients, not an
implicit default daemon bootstrap or a new target-host execution receipt. The
Current protected-production composition, controlling-terminal custody, durable
RunStart projection and separate Source16d routes elsewhere in this guide remain
in force. A pathname, registration record or observation cannot substitute for
the original live lease, authenticated peer and final owner check.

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
`HostAuthorityWriterRegistration` in `authority_host_receiver_identity.rs`.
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
four-byte big-endian length and a 16 KiB bound; requests carry checked nonzero
increasing IDs and replies must echo the exact operation and request ID.
Compare-and-swap accepts success only for the exact proposed next frontier.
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

The local control capability endpoint advertises the additive run lifecycle surface. On Unix, SIGINT and SIGTERM begin the same drain sequence; a supervisor Draining observation also closes run admission before teardown. Terminal observation remains available to an unfenced Running or Draining generation during the bounded drain/reconciliation window.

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

## 18. Source16d consolidation and current routes

The Current daemon composition and its strict typed interfaces remain the default. Source implementations are registered explicitly and selected through their own producer/consumer routes. Sharing raw storage does not make the two sealed receipts interchangeable.

| Actual registration | Preserved boundary |
|---|---|
| `production_composition` / `production_composition_source16d_v1` | Separate composition and callback contracts; Current delivery, lease and budget validation remain intact. |
| `intelligence_evaluation_source16d_v1`, `neuron_cell_evaluation_source16d`, `plasticity_source16d_v1` | Same-domain Source cohort/key/seal and owner evaluation routes; no Current strong-trust fallback to a bare Source verifier. |
| `shared_terminal_source16d_v1` | Original historical numerical format is trained, encoded and loaded through the same explicit profile. |
| `prompt_compiler_adapters_source16d_v1` and `prompt_product_source16d_v3` | Source DTOs remain explicit; unavailable physical-send capability refuses instead of manufacturing a digest or witness. |
| `main_startup_routing` | The real parsers preserve their complete original arguments, including the Current native-memory seven-argument entry. Selector tests establish routing only. |

The Current Notes V2 typed receipt and two-descriptor protocol remain distinct from the historical one-descriptor V1 description below. Root credential custody, staged bootstrap and reserved/activation sequencing are actual registered paths; source presence alone does not qualify a host. The Current read lease, original process owner, absolute budget and cancellation/unknown-outcome distinctions remain in force. The full incoming guide is retained as a parent record, including its original incomplete capabilities and original tests.

### Retained incoming parent guide

The following fenced text is the complete guide from Source commit
`16d1daa65192b152b232d3536f0a87d1fea7b11f`, at `docs/modules/runtime.agentd/TECHNICAL.md`.
Its original UTF-8 bytes have SHA-256 `9c2e52a54ae58e3b7d728c67c867cf714084986b23598d1d6ed7141eb615bf94`. The fence marks an
unaltered historical parent, including its original status, branch names and
commands; the current route decisions above govern the consolidated code.

~~~~~markdown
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

The bounded components are:

- `bootstrap and configuration loader`
- `supervision loop`
- `daemon-owned bounded run lifecycle coordinator`
- `local typed control protocol and client`
- `durable state projection`
- `readiness, bounded drain and shutdown controller`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

The default daemon in `codex-rs/hepta-agentd/src/runtime.rs` supervises its tasks through the existing `RuntimeTasks` host. The composition registers required tasks and invokes the automation-owned constructor; adding a normal optional task no longer adds a central completion enum or cleanup branch. Optional failure invokes its owner-local quarantine callback, while a failed quarantine, writer error or generation fence stops the host. Retirement uses cooperative cancellation and acknowledged owner cleanup, not a timeout relabeled as success.

Typed owner attachments in `AgentdState` remain explicit fields. `RuntimeTasks` does not load plugins, issue authority, select topology, migrate a schema or hand off a durable writer. The typed runtime catalog and the standalone Supervisor module-lifecycle source are not evidence that default Agentd implements arbitrary live topology replacement. Canonical intelligence is now routed through the existing authenticated `ObjectiveStart` control ingress only when both the bounded runner and a host-owned seven-owner invocation provider are installed. That all-or-none profile advertises `intelligence.canonical_v1`; a runner by itself advertises nothing, compatibility `RunStart` remains distinct, and unsigned evaluation input remains rejected.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

### Explicit native HOS2 observation

[`AgentdHos2Device::read_usage(request_id)`](../../../codex-rs/hepta-agentd/src/hos2_device.rs)
issues one synchronous read through the bootstrap's existing observe handle.
It requires the explicitly supplied process-bound `File` and trusted bootstrap
bytes; discovery data does not grant authority. The request ID correlates this
read and consumes no native delivery sequence. Transport failure returns an
error without retry or a substitute snapshot.

The returned `observer_space_id` identifies the observer's CapSpace, not the
controlled resource's stable object ID. The validated revision can supply the
original `install_request` CAS expectation; it may become stale before dispatch
and cannot establish an existing operation's outcome. Original K↔D admission,
FinalUse authorization, terminal publication and retirement remain with the
same recovered writer. Lowering a cap preserves already-consumed CPU time.

This API adds no CLI startup, native role loader, writer or issuer. Native
composition still requires the original recovered host and external grant
provider. The adapter's protocol tests do not establish native Agentd execution,
production authority or G2 qualification.

The [independent final-use issuer transport](../../../codex-rs/hepta-agentd/FINAL_USE_ISSUER_PORT.md)
connects an explicitly supplied private issuer descriptor to the original
writer's grant-provider seam. Its bounded transport does not supply the seven
independent production authority and recovery inputs.

### Explicit Notes destination bootstrap

`hepta-memory::ProductionNotesTarget` consumes `trill.notes.replace.v1` through
the existing `ProductionFinalUseOutboxDispatcher`. It owns no signer or durable
store. The application identity selects exactly
`trill.notes:{session_instance}:{task_id}:{incarnation}`. Raw UTF-8 request bytes,
operation identity, destination, semantic digest, scope digest, and the
revision-bound predecessor digest must match the original durable intent before
the first private-channel write. The shared wire fixture is
`codex-rs/hepta-memory/tests/fixtures/notes-target-v1.json`; it must remain
byte-identical to the OS `tests/ui/notes-target-v1.json` fixture.

The existing runtime configuration is the product entry point. A trusted host
embedding supplies all inputs below; this function is a complete composition
example, not a command that can manufacture missing deployment authority:

```rust
use std::os::unix::net::UnixStream;
use std::sync::Arc;
use std::time::Duration;
use codex_hepta_agentd::{AgentdConfig, AgentdError, AgentdFinalUseGrantProvider,
    AgentdNotesChannel, AgentdProductionOperationRuntimeConfig,
    AgentdProductionWriterHost};
use codex_hepta_cognitive_store::{CognitiveRecoveryRequirement,
    ProductionAuthorityLease, ProductionAuthorityVerifier};
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_memory::{NotesTargetIdentity, ProductionNotesTarget};

async fn configure_notes(
    config: AgentdConfig,
    authenticated_recovery: CognitiveRecoveryRequirement<'_>,
    authority: ProductionAuthorityLease,
    verifier: Arc<dyn ProductionAuthorityVerifier>,
    lease_id: String,
    lease_generation: u64,
    final_use: FinalUseAuthority,
    grants: Arc<dyn AgentdFinalUseGrantProvider>,
    identity: NotesTargetIdentity,
    inherited_channel: UnixStream,
    reconcile_interval: Duration,
) -> Result<AgentdConfig, AgentdError> {
    let recovered = Arc::new(AgentdProductionWriterHost::open_with_recovery(
        &config, authenticated_recovery, authority.clone(), verifier.clone(),
        lease_id.clone(), lease_generation,
    ).await?);
    let channel = AgentdNotesChannel::from_private_channel(inherited_channel)?;
    let target = ProductionNotesTarget::new(identity, Arc::new(channel))
        .map_err(AgentdError::Invalid)?;
    let operations = AgentdProductionOperationRuntimeConfig::new(
        authority, verifier, lease_id, lease_generation, final_use,
        Arc::new(target), grants, reconcile_interval,
    );
    config.with_production_writer_host(recovered)?
        .with_production_operations(operations)
}
```

Pass the returned configuration to the existing `codex_hepta_agentd::run`
entry with the host's existing `Arg0DispatchPaths`. Its startup validates that
the operation authority, lease and generation match the exact recovered writer.
For a host already dispatching directly through `AgentdProductionWriterHost`,
`attach_notes_target(identity, inherited_channel, final_use, grants).await`
validates the recovered mutation capability and retained live verifier before
attaching this primary destination. A combined HOS2/Notes runtime uses
`AgentdProductionOperationRuntimeConfig::with_additional_target`; it keeps the
same provider and source writer. Name the destination when dispatching through
a host with multiple targets. Registering an HOS2 destination additionally
requires the genuine native process-bound file and sealed HOS2 bootstrap page;
a host socket or application Notes channel cannot supply that capability.

Create an authority-free intent with `notes_operation_intent`, then use the
original writer's `prepare_operation(intent, NOTES_REPLACE_TOPIC_V1, raw_json)`
and the existing host's `dispatch_to_with_grant_provider(destination, receipt)`.
The scope digest is SHA-256 of UTF-8
`trill.notes.scope.v1\0{session_instance}\0{task_id_decimal}\0{incarnation}`.
The mandatory predecessor digest is SHA-256 of UTF-8
`trill.notes.predecessor.v1\0{session_instance}\0{task_id_decimal}\0{incarnation}\0{expected_revision_decimal}`.
Here `\0` denotes one zero byte. Neither value asserts that a preceding
operation completed. The application compares and updates the bound revision
on its GUI thread. A matching applied ACK proves that model mutation; only the
original writer publishes the durable source outcome afterward. Compositor
presentation and crash durability of the application document remain separate
qualification concerns.

Bootstrap must retain one end of an unnamed private socketpair and give only
the peer to the selected Notes process. Path-based sockets are rejected. The
adapter writes within the original synchronous FinalUse entry, bounds one
exchange to two seconds, and permanently disables an ambiguous stream.
Concurrent entry also fails closed; it never proves non-application. Terminal
observation sends only `observe` for the original operation and payload digest.
An absent receipt, matching visible text, application restart, or timeout cannot
be converted to success or to permission to resend. Reconnection requires new
trusted bootstrap and the original owner's recovery decision.

The normal Agentd CLI has no Notes grant-provider loader. In the owning source
roots, `AgentdFinalUseGrantProvider` is an injected production interface; its
concrete signing implementation is confined to test fixtures. Therefore a
deployment without an independently authenticated recovery cut, live source
authority/verifier, existing FinalUse trust state, real external grant provider,
or private Session channel remains blocked. Production FinalUse construction
uses `FinalUseAuthority::open_state_dir_with_issuer_keys` with the trusted bounded
issuer keyring and revocation head, a deployment-protected `AuthorityClock`, and
an independently retained `AuthorityFrontierStore`. Private issuer-key custody,
the clock and the compare-and-swap frontier still require deployment
qualification. The compatibility `open_state_dir` constructor used by the test
fixture has a system clock and no external rollback oracle; it is not evidence
that those production inputs exist. The standalone OS Session does not
export its private endpoint or register this writer automatically. No default
signer, test issuer, read-only organ, environment switch, or ordinary IPC request
fills those missing capabilities.

Targeted qualification commands (from `codex-rs`) are:

```sh
just test -p codex-hepta-memory production_notes
just test -p codex-hepta-agentd notes_
```

The host test uses the actual recovered SQLite writer, existing FinalUse path
and real socketpair with an explicitly synthetic issuer and application model.
It covers original-binding dispatch, durable publication after ACK and no
replay after ACK loss. This is not a production issuer, launched GUI, native
kernel execution, deployment activation or release receipt.

#### Session-owned descriptor handoff on Linux

The trusted parent can create a private `UnixDatagram::pair`, retain one end,
and give the other as stdin to `trill-session --notes-bootstrap-stdin`. Session
starts only its initial Build Notes task (task id 1) through this mode and sends
one bounded `offer_notes_target` datagram with exactly one `SCM_RIGHTS` stream
descriptor. Ordinary Session IPC never exports this endpoint. The source owner
checks the datagram and effect descriptor types, anonymous addresses, strict
schema, incarnation and derived destination; it receives the descriptor with
`MSG_CMSG_CLOEXEC`. Every rejection closes all received descriptors. The shared
offer/ACK fixture is `codex-rs/hepta-agentd/tests/fixtures/notes-bootstrap-v1.json`.

For an existing HOS2 or other primary destination, use the same runtime
configuration and provider. The recovered writer must still be unregistered;
the existing runtime installs the complete configuration exactly once:

```rust
// All authority, recovery and primary-target inputs are already provided by
// trusted host bootstrap; `operations` owns the existing external provider.
let (parent_channel, session_channel) = std::os::unix::net::UnixDatagram::pair()?;
let inherited: std::os::fd::OwnedFd = session_channel.into();
let mut session = std::process::Command::new(session_binary)
    .arg("--notes-bootstrap-stdin")
    .stdin(std::process::Stdio::from(inherited))
    .spawn()?;
let registered = operations.with_notes_from_session(
    &config, recovered_host.as_ref(), parent_channel, notes_final_use,
).await;
let (operations, notes_identity) = match registered {
    Ok(registered) => registered,
    Err(error) => {
        let _ = session.kill();
        let _ = session.wait();
        return Err(error);
    }
};
let config = config.with_production_writer_host(recovered_host)?
    .with_production_operations(operations)?;
// Hand this config to the existing Agentd run entry. Keep/reap `session` in
// the parent lifecycle; use notes_identity.destination_id() in source intents.
```

The supplied executable path must already be the trusted, pinned Session
binary. This API does not discover a program on PATH, install an issuer, start
an alternative daemon, or create a ledger. The complete authority verification
is reused before the handoff and at normal runtime attachment. `attached`
means only that the owner accepted explicit destination composition. It is not
an authority grant, a successful mutation, a running-service readiness token,
or a durable receipt. If runtime startup subsequently fails, the parent shuts
down/reaps its Session and preserves the original owner's recovery rules.

Direct embeddings that already dispatch through the original host can use
`attach_notes_from_session(bootstrap, final_use, grants).await` for the first
destination, or `attach_additional_notes_from_session(bootstrap, final_use).await`
to retain their existing provider. These consume the handoff channel once.
There is no replacement, second-offer, reconnect or automatic effect replay
path. The two-second handoff deadline and a lost ACK cause Session to close its
effect aliases and reap its own initial Notes child; this cleanup never asserts
that a possibly entered operation was cancelled or did not apply.

An additional ignored qualification test launches the selected real Session
and App binaries through that same parent handoff, uses the existing recovered
SQLite writer and explicitly synthetic test issuer, proves issuer refusal does
not enter Notes, then commits one real Notes replacement. Run only under an
owned isolated Xvfb, with absolute companion paths already tied to the release
candidate:

```sh
TRILL_NOTES_PROBE_ISOLATED=1 \
HEPTA_NOTES_SESSION_BIN=/absolute/pinned-os-build/trill-session \
HEPTA_NOTES_QUALIFICATION_OUTPUT=/absolute/owned-results/notes-owner-ui.json \
just test -p codex-hepta-agentd notes_actual_ui_original_owner_roundtrip --run-ignored only
```

`trill-app-window` must be beside the selected Session binary. The test uses a
fresh private runtime directory, removes inherited Hepta monitor selectors,
and waits up to ten seconds for read-only snapshots to identify the same Session
and initial Build Notes task, running with the same incarnation, the parent's
attachment ACK and the first application layout. Each snapshot exchange has a
two-second I/O deadline and a 64 KiB response bound. This readiness wait occurs
before dispatch and does not extend the Notes effect channel's two-second
deadline or confer authority. It records both executable SHA-256 values and
the observed first-layout timestamp, asks its own Session to cancel/reap the
Notes child, and cleans up its own process group. The output explicitly marks
production authority, pixels and native-kernel qualification false. Missing
display isolation or binaries fail this selected test; the normal suite does
not silently run it against an ambient desktop.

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

codex-hepta-agentd starts from AgentdConfig::from_process_environment; the optional --authbus-trust-file is protected host configuration. `HEPTA_COGNITIVE_RETRIEVAL_MODE` is a strict product-profile selector: absent/`compatibility` selects the compatibility path, `hnmf-required` selects HNMF-required mode, and any other value is rejected. The ordinary binary does not mint a `CurrentMemoryRetrievalContext`, so HNMF-required startup without an externally composed current context fails closed. The supervisor supplies the owner identity/generation and existing memory store. Stop new admissions before owner drain; an App Server interruption acknowledgement alone is not terminal task completion.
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

The configured product profile now routes authenticated `ObjectiveStart` through the canonical runner and a host-owned invocation provider, then freezes the exact prepared envelope into the existing Agentd run/context lifecycle. Bare/compatibility profiles do not install that provider, do not advertise `intelligence.canonical_v1`, and compatibility `RunStart` is never counted as canonical execution. Real provider dispatch, durable product Decision/Outcome recovery and target-host qualification remain separate boundaries.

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

## Protected production composition and optional Notes handoff

`AgentdProductionHostInputs` and `attach_production_operation_host` assemble the
original recovered writer, bounded independent issuer provider, protected
FinalUse owner, and operation runtime from explicit host inputs. The same
protected clock wraps the original live verifier throughout recovery and writer
use; configuration publishes both handles only after a final synchronous check.
Optional `AgentdProductionNotesInputs` uses the original inherited Session
`with_notes_from_session` descriptor/ACK path, with independent Notes FinalUse
inputs. An attached ACK can precede a final authority refusal; only successful
configuration returns the original Notes identity.

See `codex-rs/hepta-agentd/PRODUCTION_COMPOSITION.md` for input ownership,
transaction/failure semantics, owning-package test gates and remaining deployment
requirements. This source composition does not qualify production trust inputs,
activate the default CLI, implement the issuer service, or add Objective signing
or sender-side durable retention.

### Original Root preparation and filesystem custody

The Linux candidate composes the existing owners through
`PreparedRootAgentdConfig`, `PreparedHostAuthoritySession`, and
`receive_root_production_inputs`. These are startup boundaries around the
original Registry, writer descriptor, lease Registry, issuer, checkpoint and
two FinalUse owners. They do not define replacement identities or ledgers.

1. The original Agentd constructor consumes the original `Starting` record and
   opens its existing writer lock while still Root. `prepare_root_handoff`
   retains that exact configuration and descriptor, then releases the lock so
   the original Root fresh factory can use it. The configuration cannot be
   used as a runtime while prepared.
2. `drop_to_owner` requires the exact same process and one Linux thread before
   changing credentials. It clears supplementary groups and all capability
   sets, sets `NoNewPrivs`, drops all UID/GID slots, and repeats the original
   process credential checks. The CLI preflight must run after helper dispatch
   and before its runtime threads. Any partial failure terminates startup.
3. Original Root factories initialize and close a fresh CognitiveStore under
   the writer lock, then publish protected Current/consumer heads under the
   existing live lease and writer proof. Recovery uses `open`; it cannot call
   fresh publication or acquire a fresh-filesystem entitlement.
4. Only the session that completed fresh publication may call
   `handoff_fresh_agent_filesystem`. It requires one exact registered Agent,
   Root-controlled physical ancestry, a bounded physical file set, an absent
   consumer parent, and a preprovisioned private peer workspace or an empty
   Root workspace. Existing nonempty Root workspaces, symlinks, hard links,
   authority/data overlap and additional Agents are refused. The protected
   authority root stays outside the exposed Fleet/workspace trees. Partial
   changes remain for Root diagnosis and are never treated as new genesis.
5. Root captures a sealed, unlinked, Root-owned bootstrap from that same
   retained service, transfers it with the pre-held Root pidfd over one
   inherited anonymous datagram pair, and serves its original five lanes.
   The receiver connects all five before requesting any head, validates the
   actual Root peer and original signed writer proof, obtains the original
   opaque checkpoint token, and opens the two original durable consumer
   owners against those exact protected frontiers.
6. `finish` requires the same dropped process, unchanged original `Starting`
   identity and writer inode, and the live original verifier before and after
   reacquiring the retained writer descriptor. The recovered writer and runtime
   retain that same Root session. A real Notes route additionally requires the
   original Session target and an exactly matching pre-existing issuer policy;
   `with_registered_notes_from_session` uses the already retained Root Registry.

| Path | Owner and mode after fresh handoff | Allowed operation |
|---|---|---|
| Fleet/agents/Agent control directories and Agent run/releases | Root, dedicated peer group, `02750` | Peer reads the original manifest and lifecycle/release history; Root alone publishes |
| Original manifest and lifecycle/release JSON generations | Root, dedicated peer group, `0640` | Peer reads; no peer mutation, replacement or removal |
| Original writer lock | Root `0600`, same retained open descriptor | Peer can use only its pre-held descriptor after authenticated handoff |
| Fleet socket directory | Root, dedicated peer group, `02710` | Peer traverses to explicitly prebound endpoints; no peer pathname creation |
| Home/logs/cognitive/matrix/automation, fixed `final-use` parent | Dedicated Agent UID/GID, directories `0700`, existing files `0600` | Original Agent data owners operate inside their own scope |
| Protected Root authority, lease, checkpoint and consumer-frontier state | Original Root custody | Remains inaccessible to the Agent |

The original Fleet publication functions preserve `0640` for new immutable
generations only when Root explicitly established the exact `02750` reader
directory; ordinary registries retain their original behavior. This lets the
same `refresh_generation` read the original owner's subsequent `Running` and
`Draining` records without exposing control writes. Root must bind stream
sockets without listening; the actual dropped Agent must listen so Linux peer
credentials reflect the serving process. Socket ownership changes alone are
not process authentication.

Source: `config_root_handoff.rs`, `config_root_credentials.rs`,
`authority_host_session.rs`, `root_agentd_filesystem.rs`,
`root_production_handoff.rs`, and `root_production_inputs.rs` in the Agentd
source directory. The dedicated Root tests exercise original Registry/SQLite,
same-UID/different-GID refusal, the retained writer lock, actual unprivileged
control-write denial, readable later Root generations, and rejected filesystem
aliases. They require exact ordinary-user-built ELF receipts and an isolated
Root subprocess; no Cargo build runs as Root. Host component test passes do not
establish the complete original main/Notes/device product chain, the native G2
finite execution, or the native `8 MiB` ELF / `16 MiB` load limits.

The existing `hepta-authority-host serve-fresh-session` command now calls this
same fresh path, sends its sealed bootstrap, and serves the retained owners.
It requires `--config`, `--registration`, `--owner-pidfd-stdin`,
`--root-handoff-fd` and `--root-pidfd`. Both numeric handoff inputs must already
exist; the latter pins the same current Root PID that created the anonymous
pair before launching the child. A trusted launcher can then `exec` the Root
binary without changing that identity. The command never generates an Agent,
writer authorization, lease or policy. `serve-session` remains open-only and
rejects fresh handoff options. Optional text serving uses the same original
text validation; Notes target admission still requires the typed original
Session capability rather than a JSON target argument. This host startup seam
does not itself provide the kernel-precreated roles with their native handoff.

### Staged original Notes startup

`serve-fresh-session` accepts one optional complete group:
`--notes-launch-profile`, `--notes-reservation-fd`, `--notes-session-pidfd`,
and `--notes-deployment-fd`. The profile is a Root0600 file under the original
Root custody checks, with schema `hepta.root.notes_launch_profile.v1`, a
`grant_lifetime_ms`, the original frozen literal compiler `bindings`, and an
optional explicit `previous_recovery`. It cannot contain a Session target,
PID or nonce. The bindings and previous-recovery fields use the original
sealed `hepta.agentd.original_notes_launch.v1` representation.

The same Root process creates the anonymous Session pair before launch and
enables `SO_PASSCRED` on its receiving endpoint. Agentd inherits a duplicate of
that endpoint but waits behind the late Root handoff. Session retains both
application descriptors and sends just its actual `notes_target_reserved`
metadata. Root pins the real Session through its inherited pidfd, checks its
dedicated UID/GID and original credential restrictions, and accepts exactly
one matching kernel `SCM_CREDENTIALS` message without any transferred rights.
The target, destination and nonzero 32-character lowercase hexadecimal nonce
must agree. Root then turns `SO_PASSCRED` off on the shared endpoint before
closing its duplicate, so the subsequent original two-rights Offer has no
additional credential ancillary data.

`with_notes_startup_from_session` installs this target through the same
retained service's `with_registered_notes_from_session`. Its original issuer
must already contain the exact Notes policy, including target scope and grant
lifetime. A fresh trusted runner must obtain the actual Session target before
calling the original initializer, for example by peeking the same Reserved
packet without consuming it; it must provision the exact original policy and
writer proof through the existing Root factories. This entry never invents a
target, adds a missing policy, replaces a lease, or bypasses the opaque
original lease Registry check.

The deployment FD is a pre-created empty Root0600 sealable memfd. Before
launching the child, Root opens `/proc/self/fd/<memfd>` independently with
`O_RDONLY` and passes only that file description to Agentd; `dup` of the
producer's `O_RDWR` description is not a read-only handoff. Root fills the public deployment with
the actual Session birth and `startup_release: { target, nonce }`, changes its
mode to Root0400, applies all four seals and verifies the complete readback.
Only then does it send the original late Root bootstrap. After five-lane
connection, original recovery and optional MCP readiness, Agentd sends the
matching Activate and starts the existing two-second Offer/ACK exchange.
Root never fabricates an attached acknowledgement or receives either Notes
effect/recovery descriptor. Session's independent staged wait remains bounded;
this sequence does not lengthen the original Offer deadline.

The source regression tests use actual Unix credentials/rights and reject a
wrong sending PID, unknown fields, invalid nonce/destination, missing
credential option and unexpected transferred descriptors. They also exercise
switching back to the original strict rights parser. The separate ignored
Root test checks the empty-file/read-only boundary and irreversible seals;
it must use the same isolated ordinary-user-built ELF workflow. These checks
are component evidence, not a claim of completed native G2 or product launch.
~~~~~
