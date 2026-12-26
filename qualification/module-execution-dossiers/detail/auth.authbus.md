# auth.authbus: implementation design

Parent: `docs/modules/auth.authbus/TECHNICAL.md`. Lane: `LANE-A-FOUNDATION`.
Status: signed admission/replay, durable authorization/quota/reservation owner,
external rollback witnesses and the bounded Bao final-use composition are
source-implemented. Scoped executions at frozen heads are recorded in section 9;
final-composition qualification and independent activation/acceptance remain
separate gates. Common requirements:
`../EXECUTION_SEMANTICS.md` and `../TECHNICAL.md`.

## 1. Source and work envelope

Roots: `codex-rs/hepta-authbus`, `codex-rs/hepta-authbus-p1-3-qualification`.
Packages: `AUTHBUS-P1.3-V12`.

Do not create a second authority or execution spine. The replay store remains
the evidence owner; policy/quota/trust facts remain in the AuthBus authority
owner; final-use authority remains kernel-owned.

## 2. Public operations and contract details

`authorize(principal, action, policy_revision) -> PolicyDecision`;
`reserve(quota_key, amount, operation_id, expected_revision) -> Reservation`;
`cancel(reservation_id, expected_revision)`;
`mark_dispatch_attempted(reservation_id, effect_digest)`;
`settle(reservation_id, authenticated_terminal_evidence) -> Settlement`.
Authorization and reservation never grant provider authority.

## 3. State records and transaction design

`auth_policy` has a current head plus immutable revision history.
`quota_registry` stores exact integer limit/available/reserved/consumed values.
`quota_reservation` binds operation, amount, effect digest, policy
identity/revision/decision digest, expiry and lifecycle. Terminal rows can move
to an immutable archive without permitting operation-ID reuse. Issuer lifecycle
and trusted-time floor are durable owner facts.

Every owner table mutation marks the authority frontier dirty in the same
SQLite commit. The external witness advances by CAS only to the exact
recomputed successor frontier; acknowledgement loss is recoverable.

## 4. Deterministic algorithm and scheduling

Verify signed trusted time; evaluate current policy; atomically reserve; recheck
policy and commit `DispatchAttempted` immediately before the effect boundary;
consume kernel final-use authority; classify the observed result; settle only
with signed terminal evidence. Timeout/transport ambiguity becomes
`Indeterminate` and retains reserved quota. Restart reconciles all
`DispatchAttempted` rows before new issuance.

## 5. Capacity and performance profile

Active reservations are bounded globally at 16,384 and per principal at 1,024.
Terminal history is compacted in bounded batches of at most 1,024 while the
archive preserves idempotency identities. Policy, quota and active issuer
registries are bounded. No floating-point quota arithmetic is used. Target-host
latency, contention, recovery and disk budgets remain measurement gates.

## 6. Concrete verification cases

- BUS-01: simultaneous last-unit reservations cannot both succeed.
- BUS-02: duplicate settlement is idempotent; altered cost conflicts.
- BUS-03: expiry/restart/timeout after dispatch retains quota until signed terminal evidence.
- BUS-04: revoked/stale policy cannot cross the dispatch boundary.
- Restore: an external authority/replay witness newer than a restored database fails closed.
- DB bypass: illegal reservation transitions and deletion of live rows are rejected by SQLite.
- Product path: Bao TLS read binds operation identity, quota reservation, exact final-use tuple and signed terminal settlement.

The source contains focused tests for these cases. Section 9 records executions
at their exact frozen heads. A later combined candidate still requires its own
exact-head and merge-candidate gates before changing the qualification claim.

## 7. Integration, rollback and capability ceiling

Agentd is the named signed-message product caller. The Bao KV-v2 read adapter is
the bounded source-composed provider path for policy/quota/final-use settlement.
Both remain inactive without independently provisioned trust/checkpoint inputs.

AuthBus binds but does not implement the repository's durable
`kernel.operations` owner. Restoring any AuthBus database requires the matching
external witness; a newer witness with an older database is rollback, not a
recovery opportunity.

## 8. Current native implementation

- **Implemented entrypoints:** `SignedMessage::authenticate`;
  `HeptaEvidenceStore::enqueue_authbus_message`;
  `AuthBusAuthorityHost::{authorize,reserve,cancel_reservation,mark_dispatch_attempted,settle}`;
  `BaoClient::consume_kv_v2_with_authbus`.
- **State and recovery:** replay/outbox state is in the evidence SQLite owner;
  policy/quota/reservation/issuer/trusted-time state is in the AuthBus authority
  SQLite owner. Each has a separate externally retained checkpoint protocol.
  Pre-crash dispatch attempts reconcile to `Indeterminate` before new quota issuance.
- **Source tests:** authbus authority/quota/settlement/recovery tests, evidence
  replay/outbox/recovery tests, Agentd signed-text product tests and Bao HTTPS
  AuthBus product tests.
- **Implementation and operating references:**
  `docs/lane-a-foundation/auth.authbus/CURRENT_IMPLEMENTATION.md`,
  `codex-rs/hepta-authbus/SIGNED_ADMISSION.md`,
  `codex-rs/hepta-agentd/AUTHBUS_TEXT.md`.
- **Remaining work:** exact-head and merge-candidate qualification after the
  reviewed source changes are composed; production-durable `kernel.operations` composition;
  externally operated trust/time/checkpoint provisioning; target-host
  crash/capacity qualification; independent security review and operator
  activation/acceptance. No source change self-grants promotion or release.

## 9. Recorded scoped execution

Each row identifies the source that actually ran. Counts from separate builds
are not additive coverage and do not grant activation or release authority.

| Frozen source | Executed scope | Result |
| --- | --- | --- |
| `46128ca9dab9a4527f1c14f9b721501e1c14b6ae` | Five Bazel targets: AuthBus, Bao, evidence, qualification, Bao integration | 207 passed; one pre-existing ignored crash-child fixture; zero active skips or retries |
| `fc0325aa7ab7a3d9bf6961f4e57d606642cf56b0` | Five AuthBus cases inside the 25-case Core/AuthBus native cohort | All 25 passed; exact case identities; zero skips or retries |

The Bazel tree is `b5e2615dde2a4722471f6d0caa90a11f2aadd681` and its
result receipt SHA-256 is
`e760400919ab34fd518551d9f5b814af508dd5dc75cc87abd8c943219ca92a62`.
All 15 resolved targets, including manual targets, passed argument-comment lint.
The 420 comment edits retain the checked token/AST identity, recorded in receipt
`489dff3df0d7ce459ad9d7aeae4ef11e9ed734ada292051d63d9ffac1d493a0a`.
Both restored negative qualification cases executed in the Bazel and native
cohorts.

The native tree is `6780dba96d1017f3b3a2f8199954b52e6ec5b056` and its
result receipt SHA-256 is
`1476ab9af66e787154c1bd7321aaab87ed06e0f446bddf3d7c6da25178c91188`.
Receipt locations in the implementation map are relative to the retained
`ci-22661-20261210` audit directory. Earlier failed attempts remain separate
observations. Final composition, production-durable `kernel.operations`, external
trust/time/checkpoint provisioning and operator acceptance remain open.
