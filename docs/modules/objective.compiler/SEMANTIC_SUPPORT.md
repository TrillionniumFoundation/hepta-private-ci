# objective.compiler semantic support matrix

This document records the exact boundary between the registered `ObjectiveSourceEnvelopeV1`
syntax, authenticated admission, the owner-internal compiler IR and the generic typed
feasibility API. Structural decode support is not the same thing as executable compiler
support. Unsupported source semantics fail closed with `OBJ-E002`; they are never
approximated or silently dropped.

| Source V1 semantic | JSON/structure decode | Admission result | Owner-internal IR | Generic feasibility support | Runtime result |
|---|---|---|---|---|---|
| constraint `eq` | yes | admitted when registered/profile-bound | scalar `Equal` | scalar interval | compiled/conflict |
| constraint `lte` | yes | admitted when registered/profile-bound | scalar `AtMost` | scalar interval | compiled/conflict |
| constraint `gte` | yes | admitted when registered/profile-bound | scalar `AtLeast` | scalar interval | compiled/conflict |
| constraint `ne` | yes | deterministic reject | none | not represented by Source V1 adapter | `OBJ-E002` |
| constraint `lt` / `gt` | yes | deterministic reject | none | not represented by Source V1 adapter | `OBJ-E002` |
| constraint `in` / `not_in` | yes | deterministic reject | none | generic API supports finite enum Include/Exclude | `OBJ-E002` |
| success/terminal `eq/lte/gte` | yes | admitted when registered/profile-bound | scalar success predicate | downstream observation semantics | compiled |
| success/terminal `ne/lt/gt` | yes | deterministic reject | none | not represented by Source V1 adapter | `OBJ-E002` |
| legal/forbidden/confirmation actions | yes | registered action mapping required | legal action grammar + intrinsic `abstain` | action require/forbid/positive implication exists in generic API | compiled/conflict |
| resources | yes | all six fields mapped through frozen profile | hard `AtMost` constraints | scalar interval | compiled/conflict |
| risk / rollback / compensation / abstention rule | yes | frozen monotone profile mapping required | hard constraints | scalar interval | compiled/conflict |
| evidence requirements | yes | registered requirement mapping required | success predicate with confidence bound | scalar interval | compiled |
| soft dimensions | yes | registered unit/direction/baseline required | bounded soft preferences | excluded from hard feasibility | compiled |
| immutable identity / generation atoms | not expressible by this Source V1 constraint payload | n/a | n/a | supported by `check_feasibility_v1` typed API | typed-API only |
| positive Horn action implications | not expressible by this Source V1 constraint payload | n/a | n/a | supported by `check_feasibility_v1` typed API | typed-API only |

## Why `in` / `not_in` remain rejected

The registered Source V1 constraint object currently carries one `boundQ32` and has no
finite-set member payload. Interpreting that scalar as a set would invent semantics and break
canonical compatibility. The generic feasibility engine already supports bounded enum domains,
but Source V1 needs a separately registered additive or successor protocol representation before
those operators can be admitted losslessly.

## Public API boundary

Normal product code uses:

```text
ObjectiveSourceEnvelopeV1
-> admit_objective_v1(...)
-> AdmittedObjectiveV1
-> compile_admitted_objective_v1(...)
```

`AdmittedObjectiveV1` has no public raw-source constructor. The legacy
`ObjectiveSourceEnvelope -> compile` surface is no longer exported by default. It exists only
as `compile_prevalidated_legacy_objective_v1` under the explicit
`qualification-legacy-compile` Cargo feature for historical qualification fixtures.

## Canonical ObjectiveFunctionV1 publication

After authenticated admission and deterministic compilation, product publication calls
`encode_objective_function_v1`. It projects the admitted source, frozen profile,
admission receipt and native compiled objective into the registered canonical JSON
`ObjectiveFunctionV1`, validates that projection, re-decodes the exact bytes and
computes a protocol-wire digest.

The protocol-wire digest is intentionally **not** the native
`ObjectiveFunction::semantic_digest`. The native digest identifies the compact compiler
semantics used by `RunStartSnapshotV1.objectiveDigest`; the protocol digest identifies the
registered JSON transport including explicit evidence requirements, legal/forbidden actions,
resource endowment and deadline. The durable run-start v2 record binds both identities.
Legacy v1 records may be decoded for migration/recovery inspection but cannot be admitted
to Agentd runtime final use without the canonical protocol identity.

## Feasibility determinism

The constraint solver is deterministic for a fixed validated grammar, canonical atom set and
oracle-call budget. The explicit availability API additionally accepts a wall-clock budget and
records elapsed host time; exhaustion near that deadline is host-sensitive and is not semantic
identity. The owner-internal compiler compatibility adapter uses `Duration::MAX` so host
scheduling does not alter objective semantics.

## Explicit checkpointed proof-bearing composition

The existing public/default API above remains available with its original
compatibility behavior. The additive explicit path freezes a
`ValidatedAdmissionProfileV1` for one owner generation, calls
`compile_authoritative_objective_v1`, borrows its opaque
`ProofBearingObjectiveCompileV1` through
`encode_proof_bearing_objective_function_v1` for projection, then publishes
through `checkpointed_objective_run::compile_and_publish_validated_objective_run_v1`
to `checkpointed_run_start`. The publication façade consumes the opaque result
via `into_parts`. It does not redirect the default journal or
its retained historical readers.

The complete supported/rejected Source V1 table is unchanged. Conservative
confidence lowering uses `ceil(ppm * 2^32 / 1_000_000)` while the wire retains
ppm. Static profile/index reuse is not reuse of authentication, freshness,
deadline, trust/revocation, generation, fence or final-use permission.

The frozen proof binds the complete source envelope, profile, authentication
context, compiler contract and admitted source. Exact proof bytes/digest are
persisted in explicit RunStart V3 or conflict V2. Decoding integrity evidence
does not reconstruct an opaque compiler capability. Live admission and current
contract/profile binding remain required.

Default raw and authenticated protocol encoders still reject sub-millisecond
precision. The explicit proof-bearing projection and checkpointed coordinator
share the conservative millisecond floor. The default scalar adapter also
retains its original conflict-core order and genuine receipt replay. The
separate deterministic API does not replace those default semantics.

The real checkpointed host calls the shared typed publication validator after
durable publication, comparing stored native/protocol/proof identities and
fresh admission without a second hard-feasibility solve. Connecting a
canonical preparation owner requires its dedicated typed path and actual
authenticated provider inputs; a transient default record is not a durable
physical-frame or Initial Root binding.

The named regression sources cover signed-Q32 boundaries, unsupported-operator
rejection without partial publication, exact proof/source/profile substitution,
recovery and original default compatibility. Source presence is not an
execution pass. See the [explicit execution contract](../../readiness/OBJECTIVE_COMPILER_EXECUTION.md#12-explicit-checkpointed-product-path)
for owned-root/checkpoint separation, full-history limits and receipt evidence.
