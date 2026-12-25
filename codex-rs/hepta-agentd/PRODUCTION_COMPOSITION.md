# Production composition: current and explicit Source16d routes

The crate-root `attach_production_operation_host` keeps the Current generic
`AgentdProductionHostInputs<C>` contract. Its caller supplies an independently
authenticated current cut, the original checkpoint `Arc<C>`, and the bounded
checkpoint deadline. It verifies the exact process generation, opens the
protected original writer, checks the recovered host, acknowledges the live
post-acquisition cut, and constructs the restricted original sender before
installing both handles. A Notes descriptor acknowledgement is not that
checkpoint acknowledgement. Bootstrap failure does not roll back the real
durable recovery history or authorize an unprotected retry.

The original Source factory is available explicitly as
`production_composition_source16d_v1::attach_production_operation_host`.
Its own non-generic input and optional Notes-identity return remain distinct.
It retains its original nonzero local-generation checks and does not acquire
the crate-root checkpoint-before-install contract through a same-named alias.
Calling it is not evidence that a restricted Current sender was returned.

The authenticated Root-descriptor route is implemented separately in
`src/production_root_composition.rs`:
`attach_root_production_operation_host` and
`attach_root_notes_operation_host`, with explicit staged counterparts.
Those functions retain the real Root session, independently supplied checkpoint
and already opened consumers. They validate the actual Agentd identity and
perform the final live check through the atomic installer. The Notes-only route
does not synthesize a device target. Ordinary environment configuration does
not construct these authenticated inputs.

The Source appendix's original Root, Notes, previous-receipt and desktop-UI
handbooks are preserved in full. Their private descriptors, original grants,
same-writer checks, read-only observers and effect-specific deadlines are
requirements, not values supplied by this document. Recovered raw records do
not mint missing retirement or final-use authority. A local fixture, a handoff
ACK, an installed host, and a completed product effect are separate observations.

The original checkpoint deadline bounds its cooperative acknowledgement step;
it is not a new timeout around the entire bootstrap. All original failure,
cancellation and unknown-outcome obligations below remain in force. The
standalone operations qualification feature is a separate SQLite test domain
and does not replace the product writer or either composition route.

## Bound implementation files

- [codex-rs/hepta-agentd/src/production_composition.rs](src/production_composition.rs)
- [codex-rs/hepta-agentd/src/production_composition_source16d_v1/mod.rs](src/production_composition_source16d_v1/mod.rs)
- [codex-rs/hepta-agentd/src/production_root_composition.rs](src/production_root_composition.rs)
- [codex-rs/hepta-agentd/src/config.rs](src/config.rs)
- [codex-rs/hepta-agentd/src/lib.rs](src/lib.rs)

## How to read the retained parent documents

The current-interface guide above records the resolved routing and compatibility boundaries. The following Current parent text is retained in full with recorded layout normalization, followed by the entire Source16d document in a historical text fence. Original dates, commit identities, migration numbers, test outputs and proposed steps remain attached to their original parent scope. They do not override the guide above or establish a new qualification, activation or execution.

Current parent: `beaa1060ea8ec2b69f2f17cc8b028a7c46c1fcf5`; Source parent: `16d1daa65192b152b232d3536f0a87d1fea7b11f`.

Layout normalization only aligns the original Markdown tables and JSON examples with the repository formatter. All original prose, example values, controls and order are retained; the Source appendix remains exact original bytes.

## Retained Current document

<!-- retained-current-source sha256:56397d0ece68f7afa02953b603be7cf5a56229ebb054571572027d2ef44368d2 begin -->

# Protected original-owner production composition

> Integration scope: recovered from Rust source `17c6b903a5d5d470b72035f95bb6e087291d7e04`.
> Historical test counts and blocker descriptions below are original source records,
> not execution receipts for the current integration or production activation.

## Scope and entry point

On Linux, the embedding host may call `attach_production_operation_host` with
`AgentdProductionHostInputs<C>` before starting Agentd. This assembles existing
owners and protocols; default environment/CLI startup does not activate it.
There is no signing key, compatibility clock, recovered-cut discovery, new
writer, replacement ledger, Notes receiver, or retrying issuer in this API.

The base is the bounded issuer provider in PR #3383, on the original Notes
recovery stack. `runtime.agentd.production_operation` must still be implemented
and deployed by the independent issuer service. A transport adapter cannot
establish that service's availability, authorization policy, or key custody.

## Explicit inputs and responsibility

The embedding host must supply all seven original authority inputs:

| Input                                            | Original type / boundary                                                                                                     | Host obligation                                                                                                                                                                                        |
| ------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Independent issuer endpoint                      | Connected `UnixStream`, `AgentdFinalUseIssuerPeer`, bounded timeout                                                          | Authenticate the descriptor and pin its peer independently; support the original operation and grant schema                                                                                            |
| Protected time                                   | `Arc<dyn AuthorityClock>`                                                                                                    | Supply protected current time; unavailability and lease expiry fail closed                                                                                                                             |
| External durable frontier                        | `Arc<dyn AuthorityFrontierStore<FinalUseFrontier>>`                                                                          | Independently retain exact state and atomic CAS across rollback of local files                                                                                                                         |
| Pinned issuer keyring                            | `Vec<FinalUseIssuerTrustKey>`                                                                                                | Supply independently trusted public keys and epoch windows                                                                                                                                             |
| Current revocation head                          | `FinalUseRevocations`                                                                                                        | Authenticate current epoch, revision and revoked grants; establish freshness independently                                                                                                             |
| Original writer authority                        | `ProductionAuthorityLease`, opaque verified token, `ProductionAuthorityVerifier`, exact lease/generation                     | Preserve the original grant, owner, scope, epoch and revocation checks                                                                                                                                 |
| Independently retained current cut and publisher | `CognitiveRecoveryRequirement::ExactCurrentCut` or `Revoked`, mandatory `Arc<C: ObjectiveSenderCheckpoint>` and ACK deadline | Independently authenticate the initial current cut before recovery; authenticate and durably retain the changed live cut under the same original writer fence; a local digest or echo is not authority |

The primary `FinalUseProductionOutboxTarget` and reconciliation interval are
also explicit. Supplying a trait implementation is not proof that a clock,
frontier, issuer, or application is protected or production qualified.

`AgentdProductionNotesInputs` is optional. Its inherited `UnixDatagram` is the
original Session bootstrap channel. Its separate `AgentdFinalUseHostInputs`
must independently supply the Notes keyring, protected clock, frontier, and
revocation head; none are inferred from the target's offer or issuer response.
The original Session offer supplies the original application identity and both
effect/recovery descriptors. The composition does not create an identity.

## Order, persistent ownership and failure

1. Reject an already configured host before consulting injected target,
   clock, issuer, Notes handoff, verifier or checkpoint. Reject an invalid
   checkpoint deadline before any external input access, then reject
   revoked/wrong-owner cuts, generation mismatch, absent opaque token and invalid
   scalar inputs.
2. Wrap the original live verifier with the same protected clock used by the
   primary FinalUse owner. Check time before and after each original verifier
   invocation, including checks retained by recovery, the writer and runtime.
   Original SystemTime checks remain conservative additional restrictions.
3. Validate the independently pinned issuer peer and open the original
   keyring-aware FinalUse authority against the external frontier.
4. Open exactly one original writer with authenticated current-cut recovery.
   Validate the same recovered writer, lease and mutation capability.
5. When Notes inputs exist, open their original protected FinalUse authority
   and call the existing `with_notes_from_session` descriptor/ACK path. It
   adds the original Notes target to the same runtime and writer.
6. Call the same original writer's `checkpoint_current` with the mandatory
   checkpoint. Its lease acquisition changed the exact cut; the original
   independent recovery input is not a substitute for acknowledgement of this
   new cut. The callback runs under the original `BEGIN IMMEDIATE` full-cut
   transaction and must return the exact cut with the checked original fence.
   Create the restricted Objective sender from that same writer and checkpoint
   Arc before installation; this creates no request, event or transport.
7. After all awaits and metadata callbacks, synchronously recheck the retained
   live verifier, then assign both configuration handles without another
   fallible operation. Only success returns `AgentdProductionHostAttachment<C>`,
   containing `original_sender` and `notes_identity`. The latter is `Some` only
   for an installed original Notes target; the generic path returns `None` in
   that field.

Failure leaves both configuration handles unpublished. It does not delete or
roll back original durable recovery or FinalUse files. A retry requires fresh,
independently established current-cut and authority inputs; it cannot reuse a
suspect source or silently fall back to ordinary writable opening.

The original Notes `attached` ACK confirms explicit recovered-owner handoff
composition. It can precede a checkpoint, protected-clock or grant-verifier
refusal. This handoff does not write a CognitiveStore row, and the full-cut ACK
must not be described as a persisted Notes attachment receipt.
It is not proof that Agentd started, a grant was accepted, an effect occurred,
or a terminal receipt was committed. On final refusal the factory returns an
error, publishes neither handle, and drops the uninstalled target channels.
The original writer retains the wrapped verifier after installation, so later
mutations still reject protected-clock expiry/unavailability and live revocation.

The existing Notes receiver owns its two-second handoff deadline. The bounded
issuer provider owns its separate I/O deadline, excluding Tokio blocking-pool
queue wait. This composition does not claim an overall bootstrap deadline or
certify the latency of external verifier/frontier implementations.
The mandatory checkpoint deadline is positive and at most five seconds. It is
only a cooperative limit on the ACK future, excluding transaction acquisition,
bounded full-cut capture, synchronous future construction, live checks and
rollback. All synchronous callbacks and each future poll must be bounded and
nonblocking. Cancellation must not leave an obsolete background publication;
this API supplies no worker or replacement backend to enforce that external
contract. After the original write lock is released, later owner writes can
invalidate the acknowledged cut.

## API migration and remaining current-cut ownership

Every caller of the strict factory must now supply `checkpoint` and
`checkpoint_deadline`; there is no optional/default ACK and no successful legacy
factory overload. Consumers read the old optional identity from
`attachment.notes_identity` and use `attachment.original_sender` for the canonical
same-writer, same-publisher Objective path. The explicit
`AgentdConfig::original_objective_sender(checkpoint, deadline)` getter remains
for other trusted embeddings. Such callers can choose another provider; this
slice does not claim global enforcement outside the strict attachment path.

The original source record did not include a production implementation of
`ObjectiveSenderCheckpoint` or authenticated Cognitive current-cut latest-read
service. A real implementation must authenticate the original grant/fence,
prevent stale publishers and durably establish the exact current cut in its
independent rollback domain. The initial recovery cut still comes from that
independent authority, never from a fresh capture of the suspect database.

Bootstrap publication does not checkpoint every later owner mutation. Original
operation admission, dispatch claims, reconciliation and cognitive writes need
their own success-boundary integration. The new no-ticket entry point is
limited to a current **active** lease: after `release` or `rollback_lease` it
refuses without invoking the publisher. Terminal-cut/takeover publication needs
a separate original-authority design. Existing Notes terminal settlement writes
the original SQLite chain, while receipt retirement in that source record checks that local
terminal record and live authority without an independent full-cut ACK. This
application-discard boundary remains open; the bootstrap ACK does not close it.

## Verification and required gates

The new original Agentd tests cover issuer peer rejection, frontier/current-cut
refusal, initial and recovery-time expiry, unavailable protected time, original
verifier revocation, final metadata-callback expiry, unique writer ownership,
repeat assembly without input access, and live checks on later writer writes.
They also require an ACK of the post-acquisition cut, preserve zero publisher
calls on early refusal, reject invalid deadlines before input access and refuse
refused/held/mismatched ACKs or post-ACK authority faults without installing.
Notes tests use real socketpairs and SCM_RIGHTS: successful original offer/ACK,
missing descriptors, mismatched identity, unavailable ACK, independent frontier
refusal, and observed `attached` ACK followed by final live-authority refusal.
The latter requires both handles to remain absent and the effect stream to close
without an effect. These tests are compiled under the original Linux Agentd
package, with its actual Fleet, SQLite owner and original Notes receiver.
The added real-Notes test observes `attached`, then refuses, withholds or
mismatches the current-cut ACK and requires both handles to remain absent,
application stream EOF and zero issuer/effect bytes. The original sender bridge
consumes the returned attachment and verifies the same writer and provider.

Run `just test --locked -p codex-hepta-agentd -E 'test(production_composition::)'`
in a complete original workspace. Owning-package and reverse-consumer CI must
compile and execute this code. The isolated contracts/authority harness does
not compile the factory, SQLite owner, Tokio worker, or Notes handoff.

Local authority-only execution passed five tests with seven provider tests
filtered out, and passed Clippy with warnings denied. That harness uses the
original contracts Rust source but a different locked registry resolution
(32 entries differ from the original workspace). The original package attempt
was blocked before compilation by a partial workspace's missing
`codex-rs/aws-auth/Cargo.toml`; later complete-workspace reconstruction removed
that historical source-layout blocker. Agentd compilation later exhausted the
local resource budget before this owning package could execute. These historical
attempts are not factory test results; final-source tests and the required
owning-package CI must be recorded separately. The original memory package's
earlier 322 passing tests do not qualify this new checkpoint refactor.

Production qualification still requires the seven real external inputs,
independent issuer operation deployment, concrete parent-to-Session descriptor
custody, original-owner recovery/effect/receipt acceptance gates, and required CI.
This entry point does not sign AuthBus Objective requests. Its returned sender
reuses the original durable retain-before-send lifecycle; real authentication,
independent current-cut service and original transport remain injected host
responsibilities.

<!-- retained-current-source end -->

## Source16d historical document (verbatim)

The full Source text below preserves its original claims and procedures for comparison. Its APIs and commands must be interpreted using the explicit routes in the guide above.

<details>
<summary>Open the complete Source16d parent document</summary>

<!-- retained-source-bytes sha256:c05d85ed2a3625431898341d68cd8457cdcb349424bde5a2575b6cffd614e0f0 -->

```text
# Protected original-owner production composition

## Authenticated descriptor launch path

`attach_root_production_operation_host` is the composition entry for the explicit
original production launcher. It consumes `AgentdRootProductionInputs` from
`receive_root_production_inputs`: the actual sealed Root handoff, pre-held Root
pidfd, original live session, already activated Device/Notes consumers, protected
Current/checkpoint transport and original grant provider. It does not call the
legacy factory's `from_stream`, reopen either consumer or fall back to an
unprotected local current cut.

The launcher supplies its actual primary target, optional inherited Session
Notes bootstrap datagram, and reconciliation interval. The primary may be the
real original Android runtime target; an absent device is not replaced with a
no-op or fabricated HOS2 consumer.

The explicit `attach_root_notes_operation_host(config, inputs, notes_bootstrap,
reconcile_interval)` profile makes the actual inherited Notes application its
sole primary destination. It uses the same protected recovery once, original
Notes FinalUse owner/provider, live verifier and final atomic installation.
The original Root session still retains both already activated frontier owners;
unused Device authority has no target and creates no effect. No Android payload,
MCP connection or substitute device is required for this profile. The same
literal adapter and required UI runtime then enter the ordinary Agentd `run`.
Joint Android/Notes remains a separate explicit profile with all its actual
device inputs and checks. Notes-only success cannot qualify Android authority.

Both Root factories explicitly retain the same Notes observer for startup
receipt recovery. After the original runtime attaches its fixed destinations,
it calls the existing `attach_previous_notes_recovery` on that same writer,
on one startup blocking worker so original Root feeds keep running. A discovered
old receipt is checked against the original retained operation and gets only
read/retirement rights; it never becomes another dispatcher or grant route.

Desktop's fresh independent-incarnation store returns `previous_receipt: null`.
To recover a known pending receipt in an older independent store, the trusted
launcher must additionally call
`config.with_original_notes_previous_recovery(AgentdNotesPreviousRecoveryLaunch)`
using its sealed original startup manifest. The current target comes from the
actual Session attachment. The supplied old target/operation and frozen helper
path/hash/state directory select the existing original helper API once. The
runtime validates the original operation before starting that read-only helper.
It does not discover old effects by directory scanning or reinterpret ordinary
document reopening as effect recovery. An absent explicit old selection cannot
qualify recovery of undisclosed older independent stores.

The factory performs `open_with_protected_recovery` once, using the exact original
writer lease/generation and live verifier. The whole-owner checkpoint is bound
before that writer is constructed. It configures Notes as an additional target,
then uses the same existing atomic configuration installation and final live
authority check. Failure leaves the handles unpublished and preserves the
actual protected durable state for authorized recovery.

Its `AgentdRootProductionAttachment` returns four existing capabilities:

- `root_session`: keep the original feed alive until the runtime stops.
- `checkpoint`: reuse this exact checkpoint for `original_objective_sender`;
  do not open another writer or construct a local echo checkpoint.
- `grants`: a clone of the same original provider, also exposing its existing
  typed Objective signing method to the trusted compiler; no second socket or
  signing authority is created.
- `notes`: the read-only `AgentdNotesDocumentObserver` of the actual inherited
  Notes target. Its target is the returned application identity, and its private
  recovery lane supplies the actual predecessor revision immediately before
  compilation. A serialized target identity cannot substitute for that read.

`with_notes_from_session_with_observer` now preserves this observer in the
runtime handoff path. The older identity-only method delegates to it and retains
its existing API. The direct-host and runtime handoff test both use original
SQLite ownership and actual SCM_RIGHTS/socketpair transport, assert the same
writer remains installed, read the exact original document state and emit no
effect or issuer request. Their issuer/application inputs remain explicit
fixtures; they do not qualify a production Root deployment.

The Root launcher must separately register the actual Session Reserved target's
Notes grant route with the **same retained Root issuer/lease registry** before
effects. Activating the Notes FinalUse frontier is not that registration. The
Session offer/ACK remains bounded and startup-only. Desktop ordinary product
startup and a configured chat socket cannot manufacture this descriptor custody.

This constructor does not supply the finite literal Notes UI compiler or a
production implementation of Desktop's `ObjectiveHostAuthority`. Those must
actually consume the returned observer, original writer/sender/checkpoint and
typed Root signer, then enter the original Objective run/dispatch/terminal path.
Native text/App Server chat is a separate route and does not implicitly perform
that Notes action. The final composition execution record must cover the actual
caller, not merely these callable APIs.

## Finite Notes preparation on that same writer

The unique launcher can call `AgentdConfig::with_root_notes_literal_adapter`
after attaching the Root inputs and selecting the original Objective profile
file. It returns the configured `AgentdConfig` and a non-cloneable
`AgentdNotesLiteralAdapter` to install into ordinary `run`. The profile must
equal the shared `hepta-objective` literal Notes profile in full. Deployment
supplies its principal scope, issuer, policy generation, locale and five actual
runtime/artifact digests explicitly. This code supplies no guessed digest,
default model, authentication, protected Current or signing key.

`prepare(client_intent_id, text)` accepts only those two untrusted values. It
derives a bounded run ID from the original owner, principal and navigation ID;
an existing original sender record is returned for read/reconciliation without
observation, signing or another send permit. A new request reads the actual
authenticated control capabilities before preparation, so a startup gap cannot
consume a send opportunity. It then reads the private Notes predecessor,
refuses a pending application receipt, uses the
original 4096-text/8192-payload validator and retains the exact original operation
before typed Root signing. Protected time comes from that same live Root session,
and the source has a five-second deadline. No destination, predecessor, subject,
generation, scope, digest or signing body comes from the renderer.

Signing and observer I/O run in one bounded blocking slot; started work keeps
the slot across cancellation. Expiry is rechecked before signing, after signing
and after the original sender acknowledges its durable fence. A timeout does
not erase preparation, roll back a checkpoint, resign a retained request or
create a second ledger. `Ready` contains the original sender/ticket and exact
signed ingress already retained by that owner. The caller's `submit_once` uses
that same sender's `mark_send_started`, checks the fixed socket node and actual
kernel UID/PID before sending any bytes, enters original `ObjectiveStart` and
retains the actual transport observation. It has one absolute bounded deadline,
records exact byte progress, and preserves Unknown after lost replies. Its
observation JSON is the existing Desktop submission metadata schema; there is
no second record store. A recovered request is never sent again. This API does
not directly dispatch, issue a FinalUse grant or claim a document was changed.

The adapter's `observe_run`, `cancel` and `retained_intents` reuse original
authenticated read/control methods. Cancel reads a fresh original revision and
never retries a race. Navigation reads at most 64 original pages and exposes at
most 128 IDs, with explicit incomplete traversal; it is not a complete paginated
document archive. No renderer-supplied endpoint or expected revision is accepted.

## Original Session UI receiver under runtime supervision

The unique launcher consumes the actual inherited listening Unix socket, the
original Session pidfd and sealed Session birth identity with
`AgentdNotesUiRuntime::from_inherited(listener, session_pidfd, peer, adapter)`.
It then calls `config.with_original_notes_ui(runtime)` before the original
`run`. Installation compares the exact writer `Arc`, full Agentd identity and
actual registered Notes target. The existing `RuntimeTasks` owns the receiver
and adapter as one required task, `notes-literal-ui`; it supervises failure,
Session death, shutdown and draining without an extra daemon or runtime.

Root binds without listening and transfers only the socket node to the dedicated
Session/Agentd UID. The real Agentd process listens after dropping privileges.
Session and Agentd must share that UID because the original Desktop bridge
authenticates it in both socket metadata and kernel SO_PEERCRED. Bootstrap
checks AF_UNIX, SOCK_STREAM, listening state, the exact private node, actual
held pidfd, boot ID and process birth. Each accepted connection rechecks the
actual Session UID/PID and held lifetime. The original ObjectiveBridge v1
newline JSON request wire remains availability, literal ID/text submission,
ID-only status and ID-only cancellation. Unknown fields are rejected.

The paired Desktop decoder also accepts the optional `notes_document` response
projection. It contains the exact attached target, its current application
revision, UTF-8 text digest, pending-receipt bit and independent observation
time. The adapter reads this through the original `AgentdNotesDocumentObserver`
and its existing private recovery lane. The same single blocking slot and
queued-call deadline bound the read; Draw and the Session exchange never wait
for it. Cancellation or failed readback clears the previous snapshot rather
than renewing its freshness. No document text, effect endpoint or signer is
returned to the renderer.

This snapshot describes the current document, which may have changed since an
older request. It cannot prove that that request caused the contents, that an
operation is terminal, or that a receipt was durably retained by Root. A
`Succeeded` run is never converted into a saved-note acknowledgement. Exact
operation receipt reconciliation/retirement stays in the original writer. The
shared `notes-document-observation-v1.json` fixture is decoded by both crates;
the Desktop dependency guard binds its bytes to the exact companion source.
Older strict decoders do not accept this additional field, so ship the paired
Cargo source/locks together instead of mixing independently updated binaries.

The receiver returns a cached view and queues work within a 75 ms exchange
budget, inside the existing Session's 150 ms limit. Eight FIFO action slots
keep Cancel behind Submit; at most 128 disposable views and separately
coalesced passive refreshes bound memory. A queued action has one five-second
deadline covering its wait and original call. Expired queued actions never
enter the adapter. A started timeout preserves the original owner uncertainty
and durable fence. Authenticated control unavailability before new preparation
is shown as Unavailable and creates no delivery attempt.

After restart, status obtains `snapshot_acknowledged` from the same original
sender, validates every retained identity/frame/publication field and may query
original `ObjectiveAdmission` using the exact historical signed ingress.
Historical generation and body bytes are not rewritten. The first positive
publication is retained with the existing sender's checked transaction and
independent checkpoint ACK; contradictory later publication is rejected.
Missing history is Unknown, never a resend or no-effect proof. Polling unknown
history does not fill the bounded journal with duplicate negative observations.
Cancel is permitted only after acknowledged admission of this exact request;
a conflict cannot cancel a different run. Run completion, application durability
and Root terminal remain distinct from admission and UI transport success.

`notes_ui_*` tests exercise the real UDS/pidfd boundary and finite FIFO without
fabricating an execution owner. `notes_literal_*` recovery tests use original
SQLite with explicit checkpoint/publication fixtures. A complete production
execution still needs the actual launcher, Root authority, Session application,
terminal Current and recovery receipts on the frozen source pair.

Original-owner tests verify pending-receipt and escaped-payload refusal before
preparation, exact UTF-8/predecessor retention, duplicate operation identity
protection and zero grant/device calls. The separate shared compiler tests run
the real Objective decoder/admission/compiler with explicitly synthetic source
authentication. Run `just test --locked --offline -p codex-hepta-agentd --lib
-E 'test(notes_literal)'` and the corresponding `codex-hepta-objective` test.
The control tests additionally use real Unix socket I/O and the original SQLite
sender with explicit checkpoint/reply fixtures: wrong peer emits zero bytes,
and a reply lost after the complete frame retains one Unknown observation while
the recovered request remains unable to send. These are component tests, not an
authenticated production Root service execution.
Actual UI submission, original Root terminal, lost-reply recovery and final
receipt retirement remain execution gates until the unique launcher calls this
adapter through its complete original transport path.

## Scope and entry point

On Linux, the embedding host may call `attach_production_operation_host` with
`AgentdProductionHostInputs` before starting Agentd. This assembles existing
owners and protocols; default environment/CLI startup does not activate it.
There is no signing key, compatibility clock, recovered-cut discovery, new
writer, replacement ledger, Notes receiver, or retrying issuer in this API.

The base is the bounded issuer provider in PR #3383, on the original Notes
recovery stack. `runtime.agentd.production_operation` must still be implemented
and deployed by the independent issuer service. A transport adapter cannot
establish that service's availability, authorization policy, or key custody.

## Explicit inputs and responsibility

The embedding host must supply all seven original authority inputs:

| Input | Original type / boundary | Host obligation |
| --- | --- | --- |
| Independent issuer endpoint | Connected `UnixStream`, `AgentdFinalUseIssuerPeer`, bounded timeout | Authenticate the descriptor and pin its peer independently; support the original operation and grant schema |
| Protected time | `Arc<dyn AuthorityClock>` | Supply protected current time; unavailability and lease expiry fail closed |
| External durable frontier | `Arc<dyn AuthorityFrontierStore<FinalUseFrontier>>` | Independently retain exact state and atomic CAS across rollback of local files |
| Pinned issuer keyring | `Vec<FinalUseIssuerTrustKey>` | Supply independently trusted public keys and epoch windows |
| Current revocation head | `FinalUseRevocations` | Authenticate current epoch, revision and revoked grants; establish freshness independently |
| Original writer authority | `ProductionAuthorityLease`, opaque verified token, `ProductionAuthorityVerifier`, exact lease/generation | Preserve the original grant, owner, scope, epoch and revocation checks |
| Independently retained current cut | `CognitiveRecoveryRequirement::ExactCurrentCut` or `Revoked` | Establish that the anchor is authenticated and current before calling; a local digest is not authority |

The primary `FinalUseProductionOutboxTarget` and reconciliation interval are
also explicit. Supplying a trait implementation is not proof that a clock,
frontier, issuer, or application is protected or production qualified.

`AgentdProductionNotesInputs` is optional. Its inherited `UnixDatagram` is the
original Session bootstrap channel. Its separate `AgentdFinalUseHostInputs`
must independently supply the Notes keyring, protected clock, frontier, and
revocation head; none are inferred from the target's offer or issuer response.
The original Session offer supplies the original application identity and both
effect/recovery descriptors. The composition does not create an identity.

## Order, persistent ownership and failure

1. Reject an already configured host before consulting injected target,
   clock, issuer, Notes handoff, or verifier. Reject revoked/wrong-owner cuts,
   generation mismatch, absent opaque token and invalid scalar inputs.
2. Wrap the original live verifier with the same protected clock used by the
   primary FinalUse owner. Check time before and after each original verifier
   invocation, including checks retained by recovery, the writer and runtime.
   Original SystemTime checks remain conservative additional restrictions.
3. Validate the independently pinned issuer peer and open the original
   keyring-aware FinalUse authority against the external frontier.
4. Open exactly one original writer with authenticated current-cut recovery.
   Validate the same recovered writer, lease and mutation capability.
5. When Notes inputs exist, open their original protected FinalUse authority
   and call the existing `with_notes_from_session` descriptor/ACK path. It
   adds the original Notes target to the same runtime and writer.
6. After all awaits and metadata callbacks, synchronously recheck the retained
   live verifier, then assign both configuration handles without another
   fallible operation. Only success returns `Some(original Notes identity)`;
   the generic path returns `None`.

Failure leaves both configuration handles unpublished. It does not delete or
roll back original durable recovery or FinalUse files. A retry requires fresh,
independently established current-cut and authority inputs; it cannot reuse a
suspect source or silently fall back to ordinary writable opening.

The original Notes `attached` ACK confirms explicit recovered-owner handoff
composition. It can precede a final protected-clock or grant-verifier refusal.
It is not proof that Agentd started, a grant was accepted, an effect occurred,
or a terminal receipt was committed. On final refusal the factory returns an
error, publishes neither handle, and drops the uninstalled target channels.
The original writer retains the wrapped verifier after installation, so later
mutations still reject protected-clock expiry/unavailability and live revocation.

The existing Notes receiver owns its two-second handoff deadline. The bounded
issuer provider owns its separate I/O deadline, excluding Tokio blocking-pool
queue wait. This composition does not claim an overall bootstrap deadline or
certify the latency of external verifier/frontier implementations.

## Verification and required gates

The new original Agentd tests cover issuer peer rejection, frontier/current-cut
refusal, initial and recovery-time expiry, unavailable protected time, original
verifier revocation, final metadata-callback expiry, unique writer ownership,
repeat assembly without input access, and live checks on later writer writes.
Notes tests use real socketpairs and SCM_RIGHTS: successful original offer/ACK,
missing descriptors, mismatched identity, unavailable ACK, independent frontier
refusal, and observed `attached` ACK followed by final live-authority refusal.
The latter requires both handles to remain absent and the effect stream to close
without an effect. These tests are compiled under the original Linux Agentd
package, with its actual Fleet, SQLite owner and original Notes receiver.

Run `just test --locked -p codex-hepta-agentd -E 'test(production_composition::)'`
in a complete original workspace. Owning-package and reverse-consumer CI must
compile and execute this code. The isolated contracts/authority harness does
not compile the factory, SQLite owner, Tokio worker, or Notes handoff.

Local authority-only execution passed five tests with seven provider tests
filtered out, and passed Clippy with warnings denied. That harness uses the
original contracts Rust source but a different locked registry resolution
(32 entries differ from the original workspace). The original package attempt
was blocked before compilation by the partial workspace's missing
`codex-rs/aws-auth/Cargo.toml`; it is not a factory test result.

Production qualification still requires the seven real external inputs,
independent issuer operation deployment, concrete parent-to-Session descriptor
custody, original-owner recovery/effect/receipt acceptance gates, and required CI.
This entry point neither signs AuthBus Objective requests nor supplies their
sender-side durable retain-before-send lifecycle.

The [protected original FinalUse consumer frontier adapter](HOST_FINAL_USE_FRONTIERS.md) preserves the two fixed original owners. Its Root/data qualification does not imply service wire or recovered-writer qualification.

[Original fleet and restart durability qualification](acceptance/2026-10-23-fleet-durability/README.md) records bounded independent fixture work and canonical restart no-op synchronization; four case successes do not qualify the complete aggregate.

[Original writer succession](HOST_COLD_WRITER_HANDOFF.md) keeps actual Fleet
process binding separate from one-step local lease generation and supplies a
whole-owner Current acknowledgement without a ticket. Its 54-test component
scope uses explicit Root fixtures; real Root service/native recovery remains a
separate requirement.

[The static V2 execution record](acceptance/2026-10-23-static-authority-v2/README.md)
preserves the original default release build/shape success, failed Linux/data
attempts, separate SSD reference success and actual native500ms failure. It
does not qualify an installed production authority or recovered writer.

The subsequent [native clock-window V2 qualification](acceptance/2026-10-23-native-clock-window/README.md)
passed the same original bounds on frozen5a2+d5a (feed19ms). Checkpoint still
had no ACK; that preflight is separate from the freshcounter1/five-lane writer
composition and does not qualify production effects or recovery.

```

</details>

## Notes as the sole primary target

On Linux, `attach_production_notes_host` accepts
`AgentdProductionNotesHostInputs` and obtains the primary target from the
original Session offer. It needs no placeholder destination. The same seven
external authority inputs above remain mandatory, as do the retained verifier,
independent spawn/process binding and final atomic configuration checks. It
does not install a new Root service or replace the existing Notes startup path
and its mandatory `ControlRequired` and protected-checkpoint contracts.

Both composition functions explicitly await close of their uninstalled
original writer on a late error. The original error is preserved; a close
failure is reported with it. This does not undo recovery or lease publication.
An explicit host `close(self)` refuses shared owners or retained mutation
capabilities, and cancellation of the close future is not a close barrier.

See [Notes durable owner](NOTES_DURABLE_ORGAN.md) for observation, fairness,
retirement and the finite test scope of this embedding API.

The Current checkpoint contract also applies to this Notes-only entry.
Its input is generic over the real `ObjectiveSenderCheckpoint`, requires
`checkpoint` and a positive `checkpoint_deadline` of at most five seconds,
and returns `AgentdProductionHostAttachment<C>` with the acknowledged original
sender and `Some` of the actual Notes identity. The existing Root startup
route and its separate publication and custody checks remain unchanged.
