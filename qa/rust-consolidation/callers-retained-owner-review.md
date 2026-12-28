# Retained owner implementations and caller-set failures

## Reviewed snapshot and scope

The product/source comparison in this review uses
`0a5496dfed0ce22b8c77bbb53c614002dfc4e9db`, tree
`eb6173642339682a05423a92725429d969467b37`. The parent prepared the complete,
clean, non-sparse `qa-full-0a549` native checkout. The diagnostic reads immutable
Git blobs and validates their object identities, so later changes to other
native checkouts cannot mix source versions into this report.

At the time of this increment, all 54 ordinary lexical boundaries have been
checked: 49 passed and the five rows below failed. The 39 typed-receiver
boundaries are still running. This is a partial diagnostic, not a full CI pass.
The prompt fixture's false product classification has already been fixed by
`44bfea436820f195ee1b6d4ce834092ef7ac0296` and is absent from these failures.

| Failed boundary | Unexpected source | Product module registration |
| --- | --- | --- |
| `memory_production_writer_open` | `hepta-memory/src/cognitive_legacy_transition.rs` | None |
| `learning_artifact_verified_current_view` | `hepta-intelligence/src/cell_ridge_artifact_owner.rs` and `cell_ridge_readout_artifact_owner_v3.rs` | Both belong to an unregistered ridge artifact tree |
| `http_provider_effect_adapter` | `hepta-agentd/src/automation_effect_host_pq.rs` | None; the current host registers a different HCSN PQ module |
| `authority_lease_verify_use` | `hepta-fleet/src/durable_authority_port_v2.rs` | None |
| `authority_lease_dispatch_witness` | `hepta-fleet/src/durable_authority_port_v2.rs` | None |

Paths in tables are relative to `codex-rs/`. These are retained implementations,
not additional proved product entry points. The original all-source verifier
correctly notices their privileged calls even though the compiler does not
currently reach them. No product allowlist, independent inventory, scanner,
source root, or ignored-path rule is changed by this increment. None of these
implementations is deleted or disguised as a test.

## Memory: original Current transition and existing schema upgrade

The active route is
`lib.rs -> cognitive_store.rs -> cognitive_store_recovery.rs -> cognitive_schema_upgrade.rs`.
It exposes `prepare_schema_upgrade`, `PreparedCognitiveSchemaUpgradeV1::activate`,
and `resume_schema_upgrade`. The existing `CognitiveSchemaUpgradeHostV1` must
provide an independently authenticated current anchor or exact retained
transition. Preparation verifies authority, holds the exclusive owner guard,
copies descriptor-bound source bytes, verifies the complete old cut and exact
migration ledger, migrates a private image, and seals it. Activation rechecks
the independently retained transition and the exact old/new active image before
publishing the pointer. It cannot replace an advanced unrelated cut.

The retained `open_with_legacy_transition` is different. It directly composes
`ProtectedCognitiveCheckpoint` and the original external checkpoint transport:
independently observed Current, retained image, exact original lease chain,
original live writer, Dirty/Publishing/Current acknowledgement, and only then
active-pointer publication. The privileged writer is not returned as an
unchecked capability. Its call to `open_with_live_verifier` retains the original
verifier; `verify_current_authority` and the exact lease/fence checks remain
before publication. This local audit found no justification for removing those
gates or treating the source as an authorized product caller today.

The two routes overlap in private image recovery and migration, but their host
witness protocols are not interchangeable. There are also concrete unresolved
source/history problems in the retained tree:

- `cognitive_legacy_transition.rs` has no module registration. Its expected
  `legacy_lineage` and `capture_legacy` composition is not installed in the
  current recovery module.
- `cognitive_legacy_lineage.rs` includes four absent
  `../legacy_migrations/0018..0021` files, and the absent
  `../migrations/0019_kernel_operation_destination_insert_guard.sql`. The
  current destination guard is migration 0025. A filename replacement alone
  cannot establish the original migration descriptions, versions or checksums.
- The retained migrator copies current migration **23** while describing it as
  the terminal-revision migration. Current 0023 is typed memory admission;
  canonical federation terminal revision is **0027**.
- `LegacyPrefix::Reconciled23` takes the moving
  `REQUIRED_SCHEMA_ORACLE_SHA256`, which now describes the complete 27-migration
  schema. That is not evidence that its old 23-migration image contains the
  newer tables and guards.
- Original21 has the same fixed schema digest as active `ORACLE_21` and is
  already an approved predecessor of the existing explicit upgrade path.
  Retained Reconciled22 has the same DDL oracle as active `REPLAY_ORACLE_22`,
  but its migration ledger ordering differs. The existing whole-ledger checks
  must continue rejecting a mismatched history; a matching DDL digest is not
  permission to alias the two lineages.

**Ownership and smallest coherent continuation:** keep recovery and schema
policy with `hepta-memory`'s current owner. Reconstruct only the exact approved
historical migration identities from repository evidence, model their complete
target lineage explicitly, and adapt the original Current transport ceremony
to the existing preparation/activation boundary. Preserve the original ACK,
retained-image, lease-fence and crash tests. Do not register the old convenience
entry merely to close CALLERS, and do not migrate an unknown production database
on the basis of its version count or schema digest.

## Ridge artifacts: candidate publication versus current selected consumption

The active read/selection route is `SelectedCellCompositeV1` in
`cell_composite_current.rs`: it loads an independently selected artifact,
checks the actual owner CURRENT view, validates provenance and binding, samples
the host clock, evaluates, and rechecks time/currentness before returning a
receipt. `memory_head_candidate.rs` separately combines original owner readback
with independently signed Replay/evaluation evidence; its result is explicitly
DENY_ALL. Neither route makes the retained ridge publication builder redundant.

The retained ridge tree builds and publishes V1/V2 candidates and the
fixed-anchor g3 readout. It preserves parent/ancestor manifests, declared
dataset closures, the original publication ACK and registry history, exact
payload bytes, owner trust/storage binding, and withdrawal checks. Its
`with_head` removes its cache before acquiring a fresh view and restores it
only on success. It does not supply an independently selected live model or
installation authority.

Two actual integration gaps are already demonstrable:

1. `cell_ridge_artifact.rs` is not registered in `hepta-intelligence/lib.rs`.
   Its `CellHeadRidgeLearnerV1` dependency is defined in the retained
   `hepta-neuron/src/cell_ridge_update.rs`, which is not registered/exported
   either. Existing `cell_head_ridge` numerical fitting and `head_ridge_fit`
   exports do not expose that original update-port composition.
2. Four calls to `RevalidatingCandidate::with_current` use the old two-argument
   form. The current API requires `(current, now, consume)` and validates the
   view's validity at that supplied time before invoking the consumer.

**This increment fixes item 2 only.** Each of the two load functions and two
`with_head` functions already receives `now` and uses it for the real owner,
manifest and withdrawal checks. The patch forwards that same `now` to the
existing candidate gate. It creates no clock value, refresh fallback or new
authority. All other source bytes and every existing test/registration remain
unchanged. These files remain unregistered, so ordinary crate tests alone would
not prove that their whole retained tree compiles or executes.

**Ownership and smallest coherent continuation:** retain numerical proposal
production in `hepta-neuron` and artifact publication/readback in
`hepta-intelligence`, under the actual `LearningArtifactOwnerService`. Register
and compile the bounded original producer and its tests before exposing its
artifact API. Then compose the original cold-read/ACK/source-closure tests with
the current validity API and the selected consumer's currentness boundary.
Keep candidate evidence separate from selection, effect and installation
authority. A CALLERS path addition must follow that work, not substitute for it.

## PQ adapter: distinct ordinary-provider profile

Current `automation_effect_host.rs` explicitly selects HTTP V1, PoN V3, HCSN V2,
and Linux HCSN PQ V3. HCSN's PQ route uses `automation_hcsn_pq.rs` and the shared
`PqFinalUseGate`/dispatch lease. That gate authenticates the original signed feed,
external clock and external frontier and is part of the real HCSN driver path.

The retained `automation_effect_host_pq.rs` instead defines ordinary HTTP/PoN
**V4**. Its policy binds the exact agent/spawn generation, provider parameters,
contract, key roles, external trust endpoints and bounded historical recovery
policies. Its HTTP constructor requires an original PQ contract attestation;
it rejects a classical attestation. It authenticates the initial feed before
opening local authority state and keeps distinct issuer/feed/contract/clock/
frontier keys and trust paths outside the agent's owned roots.

These are meaningful additional policy/transport semantics, not a duplicate
of HCSN's provider. They are presently disconnected:

- The current host parser has no ordinary-provider V4 branch. An object-valued
  `provider` is rejected by the existing HCSN discriminator.
- The retained constructor initializes a nonexistent `host.pq` field and a
  bare adapter. The current host uses `pq_gate`, `EffectProvider`, an always
  present refresh mutex, and the existing fixture state.
- Its `validate_grant`, refresh and original-pending-binding checks are not
  called by current ordinary HTTP/PoN delivery or reconciliation. Registering
  just the file and constructor would not carry the authenticated feed lease
  to the actual provider boundary.

**Ownership and smallest coherent continuation:** integrate V4 through the
existing Agentd effect owner and shared PQ trust/dispatch mechanism. Preserve
the exact immutable policy digest, the V4 input bounds, the stronger original
external-root checks and historical lookup-only scopes. Pass the authenticated
lease to the concrete irreversible provider boundary and retain its binding
through uncertain-result recovery. Preserve all current HCSN/HTTP/PoN routes and
reject ambiguous profile selection. Do not introduce a classical or local
frontier fallback. Native tests must exercise V4 through the real host parser,
dispatch and original-pending reconciliation before declaring this path live.

## Fleet: witness generation currently precedes the durable mutation

The active `authority_port.rs` computes an exact allocation binding, verifies
the lease, and invokes the actual `lease_ledger::LeaseLedger::issue` inside
`dispatch_authority_lease_with_witness`. The generic owner mutex remains held
through that callback. Its clock derives from the final verification witness,
and an ahead-of-authority caller time is refused. The active ledger exposes
three resource axes.

The retained V2 port and durable store add six resource axes, persistent host/
grant/history/receipt state, and concrete renew/revoke bindings. The direct
V2 in-memory `issue_with_witness` still enters the real ledger in the callback.
The durable route does not:

1. `verify_issue_witness`, `verify_renew_witness`, or `verify_revoke_witness`
   produces an audit witness using a `|_| ()` dispatch callback.
2. That callback releases the original revocation mutex.
3. `durable_grants.rs` then awaits SQL reads, writes the actual mutation and
   receipt, and finally awaits commit.

A revocation can linearize between steps 2 and 3. The generic contract expressly
defines the serialized witness as non-authorizing, so persisting it cannot
authorize a later mutation. Neither a second check before another `await` nor
renaming the witness changes this ordering.

The durable modules and `resource_lease_ledger_v2` are not registered. The
current crate also lacks the retained owner's `sqlx`, `codex-state` and async
runtime dependencies; broad registration would therefore be an unreviewed
feature activation as well as a build change.

**Ownership and smallest coherent continuation:** keep the three-axis public
port intact. For the durable owner, prepare the exact transaction without
publishing a grant, then consume the real current lease at a concrete bounded
local commit/intent boundary while the original revocation fence remains held.
The witness must describe that actual boundary and be retained with its exact
operation receipt. Any async-to-local-owner bridge must keep custody across
cancellation/uncertain completion; it must not release the fence while a queued
SQL worker can still commit. Required regressions include revocation between
preparation and commit, stale lease/host generation, exact replay, timeout or
cancelled observer, and commit-result uncertainty. Until this is implemented
and tested, the source is not an additional authorized product caller.

## Validation and remaining status

The ridge interface patch passes `git diff --check` and changes only the four
argument lists described above. Original tests, scanner rules and existing
owner implementations are preserved. Cloud Rust tools are unavailable; native
compilation and reachable integration tests remain required.

The original five retained-source caller failures intentionally remain visible.
This review provides functional ownership and concrete continuation boundaries;
it does not equate Git ancestry, source retention, a source inventory entry or
an audit witness with an executed product integration.
