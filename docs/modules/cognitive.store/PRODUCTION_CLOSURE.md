# cognitive.store production convergence

Status: source composition recorded; exact-candidate execution and deployment
qualification remain separate gates.

This document records the current ownership and recovery boundaries. The
[technical guide](TECHNICAL.md) and [implementation map](IMPLEMENTATION_MAP.json)
must describe the same source path and keep their execution claims tied to
actual candidate receipts.

## 1. Ownership and current composition

`codex-hepta-cognitive-store` exposes the canonical cognitive-store contracts and
durable façade. Its [library root](../../../codex-rs/hepta-cognitive-store/src/lib.rs)
compiles `durable` and `v2`. The [durable façade](../../../codex-rs/hepta-cognitive-store/src/durable.rs)
re-exports the physical owner and writer/recovery types; it does not allocate a
second database or introduce an independent persistence owner.

The configured production mutation path is composed by
[`AgentdProductionWriterHost`](../../../codex-rs/hepta-agentd/src/production_writer_host.rs):

| Boundary | Current source and responsibility |
| --- | --- |
| Host entry | `AgentdProductionWriterHost::open` delegates to `open_with_recovery`, requiring an exact-current-cut recovery input and externally verified production authority. |
| Durable recovery | `DurableCognitiveStore::open_with_recovery` uses the physical `hepta-memory::CognitiveStore` owner. |
| Writer acquisition | `ProductionDurableWriter::open_with_live_verifier` retains the authority verifier and acquires the owner writer generation. |
| Product mutations | The host exposes the sealed `ProductionCognitiveMutation` capability for `remember_with_kg`, `correct_with_kg` and `forget_with_kg`. |
| Durable state | The physical owner commits source, memory, KG and provenance changes in the existing SQLite database and its registered active generation. |

The [Agentd runtime](../../../codex-rs/hepta-agentd/src/runtime.rs) reuses the
recovered host's cognitive store when a production writer host is configured.
Without that host it can open the ordinary cognitive runtime after generation
checks; this ordinary open does not establish the independently witnessed
recovery or sealed production-mutation capability described above. Product
operation composition requires the recovered writer host.

`AgentdProductionWriterHost::open_with_store` is gated by
`qualification-cognitive-write`. It does not retain a live verifier or expose
the host's production mutation capability. Its fixture results must remain
identified by that feature profile.

## 2. Memory and knowledge-fact authority

The durable memory ledger is the append-only `memory_revisions` family with its
citations and current-head projection. Durable knowledge facts belong to the
KG revision tables, including `kg_revision_fact_sets`, `kg_revision_entities`
and `kg_revision_relations`, with their immutable citation/count invariants.
The physical implementation is
[`hepta-memory::CognitiveStore`](../../../codex-rs/hepta-memory/src/cognitive_store.rs).

The in-memory [`AdmittedCognitiveStoreV2`](../../../codex-rs/hepta-cognitive-store/src/v2.rs)
provides bounded semantic ledger, image and snapshot behavior. It does not
replace the SQLite owner. `append_admitted_with_canonical_shadow` and
`bind_canonical_event_to_durable_receipt` expose semantic observation/binding
surfaces with deny-all authority. Their qualification tests and receipt checks
do not establish that every normal runtime caller invokes those surfaces.

V2 and durable-owner lifecycle rules need an explicit compatibility mapping.
The durable owner rejects resurrection from a tombstoned memory to an active
memory; a subsequent authorized forget can advance the tombstoned revision.
Replacing this behavior with V2's terminal-tombstone rule would change the
product contract. Snapshot lease bounds and canonical-event/receipt binding
also require their own tests before any broader equivalence claim.

## 3. Single-writer and mutation boundary

The configured product host must satisfy the following source contracts:

1. An independently authenticated exact-current-cut input and an externally
   verified `ProductionAuthorityLease` identify the owner and recovery state.
2. Recovery retains the exclusive store fence while the recovered writer is
   admitted. The writer's OS lock, lease head and requested generation must
   agree with the grant-bound owner/fence state.
3. The retained verifier is checked again for production semantic mutation;
   revocation must stop the write without advancing the durable cut.
4. The sealed mutation capability performs operation admission, source/memory/KG
   changes and provenance completion within the owner transaction.
5. Failed semantic validation or native integrity validation must preserve the
   transaction boundary and the appropriate durable outcome.

The host shares the recovered owner with its read runtime. Tests that open the
physical owner directly remain owner-level qualification; they do not prove
the configured product-host composition by themselves.

## 4. Reopen and recovery guarantees

### Ordinary durable reopen

`DurableCognitiveStore::open` opens/migrates and verifies the selected active
SQLite generation. A close/reopen qualification must compare the selected
database path, committed content and complete recovery anchor at the relevant
cut. Capture a writer's comparison anchor after its intended lease release,
because lease transitions are themselves durable state changes.

The real owner tests in
[`cognitive_store_tests.rs`](../../../codex-rs/hepta-memory/src/cognitive_store_tests.rs)
cover committed source retry through a live WAL and after awaited pool closure.
The product tests in
[`cognitive_store_product_writer.rs`](../../../codex-rs/hepta-agentd/tests/cognitive_store_product_writer.rs)
exercise recovered host mutations and reopen. Their exact selected identities,
feature graph and assertions must accompany any retirement-equivalence claim.

### Writable exact-cut recovery

Writable recovery is source-implemented in
[`cognitive_store_recovery.rs`](../../../codex-rs/hepta-memory/src/cognitive_store_recovery.rs).
It retains file descriptors and a store fence, bounds copying of database/WAL/
journal state into a private generation, checks the independent current cut and
production authority, verifies/checkpoints the copy and publishes the active
generation. The host's `open` path calls this recovery boundary; it does not
substitute an ordinary open when the requested recovery fails.

The source implementation and the presence of
[recovery tests](../../../codex-rs/hepta-memory/src/cognitive_store_recovery_tests.rs)
are separate from successful exact-candidate execution and target-host
qualification. An anchor captured from the same database is a useful test
observation; a deployment host still has to authenticate its currentness
independently before using it to admit a writer.

## 5. Legacy-to-owner cutover

The existing SQLite format remains the physical authority. Route convergence
must preserve its memory, tombstone, citation, KG and provenance state; it does
not introduce a dual-write phase.

For an intended installation transition:

1. Quiesce new production writes and reconcile durable outbox outcomes to a
   recorded watermark.
2. Complete the supported old-writer lease transition and retain its terminal
   state together with an independently authenticated current-cut witness.
3. Verify the database/schema and memory/KG lineage invariants required by the
   candidate binary.
4. Supply the recovered host with that witness and externally verified authority.
   Resuming an existing active generation and acquiring a successor generation
   are different owner operations; qualification must exercise the intended one.
5. Compare the recovered logical cut and any explicitly expected writer-lease
   changes before admitting a semantic mutation. Writer acquisition must not be
   mistaken for an unchanged whole-database anchor when it adds lease events.
6. Execute a canary mutation through the sealed host capability, reconcile its
   outcome and verify the resulting cut after reopen.
7. Promote the route only with current exact-candidate and deterministic merge
   evidence plus the deployment's acceptance record.

The host must not manufacture a current-cut witness or authority grant in order
to complete these steps.

## 6. Rollback

Rollback requires a compatible reader/writer and the supported authority/lease
transition for the current durable state:

1. Quiesce the candidate writer and reconcile known durable outcomes.
2. Record its terminal lease state and verify schema/format compatibility with
   the rollback binary.
3. Obtain the externally verified recovery/lease inputs for the intended writer
   transition; an old active fence is not a substitute for that transition.
4. Reopen through the supported recovered host boundary and verify the current
   memory/KG cut before admitting writes.

If compatibility or independently current recovery evidence is absent, rollback
qualification remains open. Logical tombstones do not prove physical erasure,
backup deletion, derived-artifact revocation or model unlearning.

## 7. Required qualification and source retirement

The following evidence must identify the exact candidate, selected tests,
feature graph and terminal result before the corresponding execution claim is
raised:

- Current cognitive-store semantic tests, including snapshot/image and
  event/receipt compatibility assertions.
- Physical memory-owner tests for WAL/close/reopen, CAS, transaction rollback,
  migration and lease ownership.
- Default product-host tests for exact-cut recovery, sealed semantic writes,
  authority revocation and persistence of the final released cut. Qualification
  feature fixtures remain a separate result.
- Explicit child-process crash/reopen cases, with ignored tests selected
  deliberately rather than counted from their source presence.
- The intended native/default consumer graph and relevant strict compilation
  checks, plus deployment-specific performance and platform evidence.
- Consistent module registry, implementation map and documentation statements.

Before retiring a superseded source/test pair, map every old observable
invariant to current reachable tests, qualify any missing assertions, remove
stale route descriptions and verify that the original blobs remain recoverable
from an independently checked backup. Recheck Rust module roots, build inputs,
oracle manifests, references and documentation inventory on the retirement
candidate. Keep that deletion separate from semantic changes and their tests.

## 8. Claim vocabulary

- **Source composition recorded**: the referenced host, façade, writer and
  physical owner exist with the documented call relationships.
- **Candidate execution qualified**: terminal receipts identify the exact
  source, tested feature graph, real selected test identities and observed
  outcomes.
- **Recovery admission qualified**: exact-cut, descriptor/fence and authority
  behavior have passed their required tests on the stated candidate/platform.
- **Activated / accepted / released**: external lifecycle decisions with their
  own records; source mappings and test fixtures do not imply these states.
