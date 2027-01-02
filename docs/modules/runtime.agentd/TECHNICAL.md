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
to retain their existing provider. These consume the handoff channel once.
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

### Retrieval terminal capture and candidate composition

The explicit V2 preparation and commit in
`native_retrieval_terminal_capture.rs` use the configured retrieval and learning
owners. Preparation binds the original Decision, Started/native terminal,
physical record, both Ledger identities and the distinct published, owner and
additional context digests. The original Observer signs the Outcome and its
relation separately. Commit rechecks current source permission, the original
assignment and both signatures before the learning owner appends. Each Ledger
keeps its original writer and witness; this is not a cross-store transaction.
A refusal after append retains the actual acknowledgement and cannot authorize
another provider effect. Ordinary V1 capture and Observe bytes remain unchanged.

`shared_terminal_retrieval_runtime.rs` and
`shared_terminal_retrieval_dataset.rs` join that signed material to the unchanged
V3 dataset. The runtime borrows retrieval then learning, without holding either
synchronous guard across an await. It checks bounded requests before queue
admission and binds every relation to the current exact Memory Replay source,
consumer, workspace, policy revision and parameter scope. A new Generator
attestation cannot replace the original capture's source revision.

Historical dataset storage uses `SharedRetrievalDatasetV1::export_history` and
the bounded `SharedRetrievalDatasetHistoryV1` decoder. The encoded 16 MiB limit,
128-relation limit, individual 32 KiB capture limit and 1 MiB aggregate capture
limit are checked before `RestoreRetrieval` enters the existing runtime queue.
The request awaits current Memory Replay support before either Ledger mutex is
held, then uses the original retrieval-to-learning lock order and samples time
inside that pair. Every retained relation must still match its exact original
source revision, consumer, workspace, policy and scope. Only the configured
owners can admit the original full historical V3 membership and acknowledged
witness prefixes again. Decode and export renew no permission. This restores
dataset input for fresh admission; candidate/model process restart recovery and
production activation remain separate obligations.

The existing runtime Publish, Load and Predict requests pass current two-owner
checks into `shared_terminal_cell.rs`. Publication/load also retain the artifact
owner's actual snapshot, payload and registry checks. Source loss after a
publication acknowledgement keeps its receipt while refusing a usable handle;
a failed prediction source check closes loaded state. The candidate retains a
process-local lineage object. A durable candidate codec and restart recovery
remain separate work, as do HIA host replacement and production activation.

Source verification obligations are
`src/native_retrieval_terminal_capture_tests.rs`,
`tests/native_retrieval_terminal_capture_durable.rs` and
`src/shared_terminal_retrieval_candidate_tests.rs` and
`src/shared_terminal_retrieval_restore_tests.rs`. Historical restore source tests
cover reopened original owners, unchanged physical files, current Observer/Memory
revocation, missing original owner and corrupt/trailing/oversized input. The
durable native fixture
uses `tests/support/native_capture_driver_host.rs` and
`tests/support/native_capture_observer_endpoint.rs`; its cold Query must not
replay a provider effect. These paths identify source obligations, not execution
PASS results. Qualification receipts must bind the final integrated source.

### Physical output to a retrieval-bound candidate

The Worker retained-relation API connects the original acknowledged V2 capture
to the existing FreezeRetrieval and TrainRetrievalBound requests. It reads the
original journal and performs only HistoricalDecision and HistoricalOutcome
queries; it does not replay provider/Observer effects or create another writer.
Freeze still checks the full signed relation set against both original owners,
and training retains current Memory Replay and Generator checks.

`tests/support/native_retrieval_candidate_loop_tests.rs` is the source fixture
for this composition. It uses the actual Agentd/App Server/Worker request path
and a local deterministic provider fixture, separates the observed physical
output from its evaluation target, rejects incomplete and duplicate relations,
and checks same-episode Decision substitutions, cold journal reads, duplicate
requests and later Memory permission loss. Historical receipt comparisons keep
the original append identity and use the independently verified current witness
frontier; both ledger files, both witness files and the journal remain unchanged
by the read-only bridge. Its candidate table is read-only and
does not acquire production activation authority. Complete default/native owner
qualification and the final merged source still require their original gates;
this navigation records source obligations only.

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


### Retrieval publication and model cold recovery

The existing typed runtime request `RestoreRetrievalPublication` accepts a `SharedRetrievalPublicationHistoryV1` produced by the versioned `HRTART01` decoder. Its private fields are historical claims, not an admitted dataset or usable publication/model handle. Checked framing rejects corruption, trailing bytes and unsupported fields before admitting work to the queue. Limits are 16 MiB for the complete history, 512 KiB for metadata, 1 MiB for payload, 128 original Generator bindings, 128 unique actions and 1..4096 minimum samples per action. The nested dataset history keeps its existing 128-relation and 1 MiB aggregate capture limits. The package contains no trusted CURRENT floor, current runtime generation, readiness, selection, activation or serialized model capability.

Recovery first queries the configured Artifacts owner for the original acknowledged request. It then awaits current Memory without a synchronous Ledger lock, acquires the configured retrieval owner before the learning owner, and samples the current time inside that owner scope. The original historical dataset codec and two-owner admission recheck complete membership, signatures, active rows and acknowledged witness frontiers. Original pure training rebuilds the candidate; the original prepare function must match its source-use digest, entire payload and manifest/admission to the retained signed request. No publication or other external effect is repeated.

The recovered Publication remains distinct from a usable model. Its Artifacts CURRENT must be read with the service's independent configured floor and current trust. A later legitimate registry head may contain the original publication as an eligible prefix. The original Load path reads and verifies the actual payload file before constructing a new runtime model; deleted or corrupt payloads cannot be replaced by package bytes or a former `Arc`. Loading and each prediction recheck current Memory, both Ledger owners and current Artifacts, including after an await. If recovery loses current source availability after finding the original ACK, the error retains that actual receipt.

The exercised cold path drops the old retrieval and learning owners, Artifacts service and runtime/model, reopens those original durable directories and uses a fresh Fleet-issued runtime identity. It reuses the configured Memory owner. This scope does not establish an independently cold Memory owner, arbitrary candidate/model formats, full Agentd product recovery, default HIA activation, production deployment or release. Existing ordinary training and publication contracts remain available and are not silently converted into retrieval recovery.

The ten focused cases in `shared_terminal_retrieval_publication_restore_tests.rs` complement the existing dataset cold recovery and source revocation tests. They require unchanged artifact-directory and Ledger bytes during restore/load/use, rejection of old runtime handles, independent-floor enforcement, preserved historical ACK on current-source failure, current trust and witness checks, exact signed-material binding and a later legitimate CURRENT prefix. The versioned historical decoder is not a rollback strategy: any rollback must retain compatible readers and the complete durable history of effects already performed.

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

- `codex-rs/hepta-agentd/tests/support/native_retrieval_candidate_loop_tests.rs`; named case: `candidate_loop::actual_retrieval_output_to_acknowledged_learning_and_next_candidate_without_replay`. This source obligation keeps the original physical fixture and complete owner scopes.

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

## 18. Opt-in HIA learned prediction ordering

The existing `PinnedCognitiveRanker::rank` supplies supported prediction values to
`hia/cognitive_learned_order.hepta` when `hia-native` is enabled. Each signed
FixedQ32 raw value keeps all 64 bits. The selector orders larger values first and
retains the original candidate order for ties. The original 1024-candidate bound
and whole-ranking abstention for unsupported model cells remain part of the
ranker contract.

`cognitive_learned_order_native.rs` encodes the borrowed frame and validates the
complete returned permutation before updating any context item. It rejects an
incorrect extent, version or count, duplicate indices and indices outside the
admitted input. A native boundary failure returns through the existing ranker
unavailability path. The ranker continues to own identity, authenticated CURRENT
views, artifact revalidation and model prediction; the existing domain owners
continue to handle learning records and external effects.

The byte contract is `hia/cognitive_learned_order.buffer_contract.json`. The raw
ABI gate extracts the original Rust comparator from its frozen fixture and
checks full signed boundaries, stable ties, framing, memory regions and parallel
calls. Typed boundary cases live in
`codex-rs/hepta-agentd/src/cognitive_learned_order_native_tests.rs`; loaded-model
consumer cases remain in `cognitive_ranker_tests.rs`. Current locked aggregate
builds and the complete Agentd consumers under both feature configurations are
the admission gates for each integrated source tree.

### Publicly evaluated learned ranking in the physical path

The additional `evaluated_candidate_loop::publicly_evaluated_ranker_reaches_context_output_learning_and_next_candidate` case loads its initial model through the public evaluated-ranker API. Both independent evaluation windows and the selected artifact bind the exact encoded payload digest. The existing Fleet transition owner allocates the matching host generation before any physical request. Two admitted Memory candidates then reach the real provider request in learned order; complete ranker counters distinguish application from abstention.

The same case follows the two original physical requests through acknowledged learning, a cold read of the existing journal, FreezeRetrieval and TrainRetrievalBound. It compares complete owner records and the original selected-artifact files after the read-only steps, and checks one provider/Observer invocation per request. The pre-existing product-loop case remains intact. This source obligation requires the final integrated default and native consumer gates; it does not enable a model or transfer writer authority.

### Context ACK time and control connection completion

Each context-planning host supplies one monotonic clock to publication, lease admission and the final learning ACK check. Production reads `Instant::now`; the explicit test constructor permits a local manual clock so identity tests do not depend on scheduler latency. The ACK boundary regression accepts 999,999 microseconds and rejects 1,000,000 microseconds under the original one-second lease. Existing real-clock expiry coverage remains in place.

The Unix control listener owns its admitted connection tasks. Cancellation stops new admission, then joins the existing two-second connection envelopes; listener completion therefore includes release of their connection permits and captured state references. The shutdown regression uses a real local socket with a partial frame and the existing three-second runtime grace. Blocking operations retain their separate owners and completion rules.

Bounded RPC errors include frame classification and byte count without payload contents. Worker regressions attach operation context to failures while preserving their original assertions, effect order, deadlines and retry counts. These source changes require fresh default and native preparation and consumer execution. The retained failures remain failures of their original source commits.

### Complete native lookup under the existing rank owner

With `hia-native`, `PinnedCognitiveRanker::rank` uses
`cognitive_rank_batch_native::score` to pass at most 512 ordered actions per call
to the loaded Bellman model. HIA performs the complete grid lookup through
`LoadedTabularOperatorV1::predict_batch`; the existing learned-order kernel then
orders the signed Q32 results. The owner still rejects more than 1,024
candidates before consuming CURRENT, and commits no partial reorder.

An unsupported cell keeps the existing whole-ranking abstention and successful
CURRENT cache-restoration path. Other prediction failures keep the original
error propagation, prediction-failure counter and cache behavior. A later
action-encoding error is delayed behind preceding predictions in the same
window. Stable ties retain original candidate order. Native transport or
malformed-result failures never fall back to Rust search.

The three cases in `cognitive_rank_grid_owner_tests.rs` use the real pinned
ranker and CURRENT witness: complete 1,024-item ranking with negative scores and
stable ties; a missing cell in the second window followed by a valid rank; and
1,025-item rejection before a subsequent valid rank. They extend the retained
default and native owner suite. The existing Objective/Memory-KG/NDU/Context
physical-output, Observer, Freeze/Train and cold-read integration cases remain
mandatory consumers of the integrated source. Source registration does not
establish those runtime results or transfer any durable writer.
