# Shared numerical work and separate member adoption

## Actual owners and profiles

The optional `AgentdSharedCellCircuitBootstrapV1` is installed with the actual
Cell evidence handle and an unused concrete `FrozenCellActionHeadBatchV1`.
`AgentdConfig::with_shared_cell_circuit_runtime` requires the evidence owner and
excludes simultaneous installation of the old single-head Circuit owner. It
does not create source enrollment, a Replay grant, teacher consent, or effect
authority. The existing single-head profile remains available unchanged.

Observe still uses the original per-activation computation profile and real
evidence-owner query. `cell_circuit_observation.rs` holds the original canonical
response, source binding and predecessor verification, shared by both owners.
The source lookup is exact; the owner does not substitute a newer checkpoint.

For a shared Decide, `cell_circuit_shared_plan.rs` loads every actual run,
immutable definition, activation, completed Observe predecessor and its durable
response. It validates each ordered cold head and route plan, then requires
equality of the **whole** observation. Scope, principal, numerical source run,
frontier, projection recipe and actual feature/head generation remain fixed.
Equal feature values alone do not make two observations interchangeable.

This stage groups different Circuit runs under one Automation owner. It does
not add same-run fanout, merge source principals, loosen a feature generation,
or join independent owner databases. The Circuit run IDs and ordered membership
enter the request identity. They are distinct from the common source Cell run.

## Persistent admission and result ownership

`admit_shared_circuit_computation_v2` first validates all requested members in
one `BEGIN IMMEDIATE` transaction using the original per-activation claim/fence,
Fleet lease, monotonic time and original-claim timestamp checks. No insert occurs
until every member passes. The transaction then inserts one group, all original
per-activation computation rows and the ordered membership links. Existing
single execution or overlapping different group membership rejects the whole
new group. An exact existing group returns data, never a new ticket.

Only successful acknowledgement of this new commit creates the private,
non-Clone, non-Deserialize `CircuitSharedComputationTicketV2`. Agentd retains that
ticket with the original result bytes. First result append requires a reference
to the original ticket. Equal-byte retries are idempotent; different bytes
conflict. Existing/readback data cannot recreate this writer or dispatch right.
The legacy per-member result writer refuses new shared member rows.

The shared response and all member references are retained in one transaction.
There is one full numerical response/cost blob. Each member holds a canonical
reference to the group work, its ordinal and the shared response digest. The
reference has a new profile and cannot be decoded as an old complete single-head
response. No member receives another copy of the Encoder owner-entry charge.

The outer `shared_work_digest` is the SHA-256 of the full durable group request.
The original inner `numerical_request_digest` is retained separately. This is
an explicit new evidence profile, not a relabeling of the numerical library's
existing digest. Every member references the same outer shared work; the group
also commits the exact original numerical request and ordered head bindings.

## Dispatch and crash boundaries

Only `New(ticket)` enters the concrete batch once. Before that call, the owner
holds a retained slot with no bytes. Failed capture/encoding leaves it occupied;
another operation cannot overwrite the port's only live result. Complete bytes
must be durably acknowledged before the slot is released. Commit errors retain
an unknown-admission hold and force readback. Missing readback is still pending.

A complete response containing `Indeterminate` is not a terminal result. It
remains a recorded unresolved computation, never an abstention or a completion.
The same live numerical owner refuses another work key. Exact readback preserves
the original receipt and cost. The independent evidence owner can still answer
source lookups; it is not the unresolved numerical owner.

After a resolved response is retained, each member separately calls the existing
`complete_circuit_activation_v2` gate with its current fence. One stale or
terminated member cannot borrow another member's fence. Its refusal neither
discards the observed shared work nor reruns the other heads. Result retention
itself is allowed after member lease drift or termination and does not adopt.

Under one linearizable, non-rolled-back owner database and this private worker
protocol, each member can belong to at most one newly admitted group. Two groups
with an overlapping member cannot both obtain a new ticket; the same group also
cannot obtain two. This is an owner-local at-most-once dispatch property.

Admission can commit and then fail readiness before any numerical call. That
case intentionally remains pending with zero calls; automatic termination is
not established. The system also cannot infer backend quiescence after a cold
process restart. A new owner has no durable physical-backend-wide unresolved
identity protocol: reading an old pending key fences this instance, but creating
a fresh owner is not proof that an old remote computation stopped. Disk rollback,
database copies and separate owner databases are outside the uniqueness proof.

## Costs and qualification

Numerical evidence records one Encoder owner entry and every attempted marginal
head, including value and uncertainty readout. Product counts are bounds, not
executed MAC counts. The numerical elapsed window excludes construction, source
queries and SQLite work. Group admission/readback use bounded member reads and
updates; open recovery uses 64-key pages in one read snapshot and checks every
group's hashes and references. These operations have real nonzero cost.

The new SQLite controls exercise two-connection races, complete-group refusal,
immutable late result retention with independent adoption, and one-sided result
or membership corruption. The Agentd controls use real `Agentd::run`, Cell journal,
Fleet and SQLite owners with a clearly synthetic numerical driver. They cover
wrong source commitment, ordered head mismatch, one forward for two heads,
history replay after last-key eviction, and sticky indeterminate dispatch.

Native results must be read from the final original logs and source inventories.
The old 324-test Neuron and other earlier green snapshots are not qualification
for this composed tree. Neither local tests, content hashes nor numerical outputs
certify teacher truth, independent generalization, reward uniqueness, useful
work, or a new foundation model.
