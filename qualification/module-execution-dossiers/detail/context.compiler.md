<!-- GENERATED FILE: edit MODULE_MANIFEST.json and run scripts/generate_context_compiler_module_docs.py --write. -->
# Execution dossier: `context.compiler`

## 1. Evidence identity

- Reviewed base: `78ad401a54d2da53a27ac9190553244e3d76caf4`
- Working branch: `integration/context-compiler-six-heads-20261210`
- Manifest SHA-256: `74abe29872b59b2b5eb7e18ca7a28c192acff2374703235ad58a6f8074a26749`
- Generator: `scripts/generate_context_compiler_module_docs.py`
- Qualification workflow: `.github/workflows/context-compiler-qualification.yml`
- Receipt artifact: `context-compiler-qualification-receipt`

## 2. Current truth matrix

| Dimension | State | Evidence-based interpretation |
|---|---|---|
| Core implementation | **complete** | V2 compilation, verified admission, canonical byte coverage, typed snapshot successor, attachment, delivery preparation and provider evidence observation are implemented. |
| Product composition | **partial** | The registry/intelligence/Agentd path, durable stage owner, exact encoded-body observer, signed-source compiler and explicitly selected runtime callbacks are connected in source. These separate contracts are not yet one default serving and terminal path. |
| V2 provider closure | **incomplete** | Core enforces the exact encoded-body callback, while the explicit developer-payload runtime has its own identity and lifecycle. A host-pinned authority, qualified concrete tokenizer and sole-path full-request preparation/terminal composition remain open. |
| Current-head qualification | **absent** | No immutable qualification receipt for the exact branch head may be claimed before the qualification workflow completes. |

This dossier does not infer release qualification from source presence or a historical workflow.
Only a successful receipt whose `headSha` equals the reviewed commit may change the fourth state.

## 3. Implemented controls

- Verified admission records and complete revocation snapshots.
- Deterministic context selection with mandatory trusted/schema floors.
- Compiler-owned canonical serialization and complete byte coverage.
- Typed snapshot succession for the immediate pre-dispatch recheck.
- Exact provider-request coverage with one canonical context segment and approved typed framing.
- Tokenizer attestation bound to provider, model, binary, version, vocabulary and normalization.
- Existing provider-receipt validation and terminal disposition mapping.
- Deny-all authority on every newly minted proof.

## 4. Product composition finding

The source product path is real rather than hypothetical: prompt registry compilation feeds
`hepta-intelligence`, Agentd owns durable staging, and Core now observes the exact encoded body before
transport. Composition remains **partial** because the authoritative admission owner, qualified
concrete tokenizer and sole-path V2 terminal persistence are not yet all active in one effect-bound
ceremony. The strict API fails closed rather than falling back to registry token costs.

## 5. Byte-identity audit

| Object | Owner | Exact material | Digest / witness | Security meaning |
|---|---|---|---|---|
| canonical context bundle | context.compiler | Selected realized context items plus canonical envelope and item headers. | `CanonicalContextCoverageV2.payload_digest` | Every byte is covered; selected item bytes are exact and framing is compiler-owned. |
| prompt fragments | hepta-intelligence / ext.hepta-prompt | Developer-policy fragments projected from the canonical context for host composition. | `PromptRuntimeAttachmentV1.source_binding_digest` | Binds the product projection, but is not itself the complete provider request. |
| provider final request | provider host | Exact bytes submitted after all provider/model framing and request construction. | `VerifiedProviderRequestV2.request_digest` | Exact-tokenizer input; must contain one canonical context segment and only approved typed framing. |
| provider wire semantic digest | core model-provider policy | Secret-free canonical semantics of the physical provider send, excluding credentials and timing. | `ModelProviderInvocationInput.wire_semantic_sha256` | Binds transport semantics; it is not interchangeable with the final-request byte digest. |

The acceptance criterion is byte identity, not merely semantic similarity. The provider send must
consume the request represented by `VerifiedProviderRequestV2`; rebuilding from fragments after
tokenization invalidates the attestation.

## 6. Required execution order

```mermaid
flowchart TD
    N0["authoritative registry/admission snapshot"]
    N1["verify_admission_snapshot_v2 + verify_admission_v2"]
    N0 --> N1
    N2["compile_v2"]
    N1 --> N2
    N3["compiler-owned canonical serialization over realized bytes"]
    N2 --> N3
    N4["exact tokenizer over canonical context"]
    N3 --> N4
    N5["build_attachment"]
    N4 --> N5
    N6["typed current snapshot successor"]
    N5 --> N6
    N7["prepare_delivery_from_successor_v2"]
    N6 --> N7
    N8["host materializes and byte-covers the provider request"]
    N7 --> N8
    N9["exact tokenizer over final provider request bytes"]
    N8 --> N9
    N10["Core observes the exact encoded body"]
    N9 --> N10
    N11["durable dispatch claim before transport"]
    N10 --> N11
    N12["physical provider effect"]
    N11 --> N12
    N13["canonical provider terminal receipt"]
    N12 --> N13
    N14["independent delivery verifier + observe_provider_bound_delivery_v2"]
    N13 --> N14
    N15["durable ContextDeliveryReceiptV2"]
    N14 --> N15
```

## 7. Test evidence expected from the exact head

The qualification receipt must show successful formatting, focused compilation, strict clippy,
unit/adversarial/generated-corpus tests, cargo-deny, Bazel and repository source/readiness checks.
The workflow records failures instead of deleting or rewriting them and uploads the receipt with
`if: always()` semantics.

## 8. Remaining closure items

1. Move admission issuance and current revocation snapshots to a construction-closed registry authority owner.
2. Select and independently qualify the concrete provider/model tokenizer executable and artifacts.
3. Run prepare_delivery_from_successor_v2 from the exact-body pre-transport callback, not only before staging.
4. Make ContextDeliveryReceiptV2 the sole durable terminal accounting path and reconcile Indeterminate attempts.
5. Feature-gate the V1 runtime path after strict-path product qualification.
6. Produce exact-head, synthetic-merge, target-host benchmark and independent security-review evidence.

## 9. Reviewer decision

The core design is complete and materially stronger than the prior trusted-serializer/registered-
count path. Product release remains blocked on host exact-tokenizer composition, sole-path durable
V2 terminal accounting and an all-green receipt for the exact reviewed SHA.

## 10. Native V2 contract and original source verification cases

The design inherited from source commit
`16d1daa65192b152b232d3536f0a87d1fea7b11f` remains part of this dossier.
Its operation descriptions are contracts, not a claim that every conceptual name
is a native function or that a source test has run on the combined head.
The current generated truth matrix and exact-head qualification requirements above
remain in force.

The compiler owns no authoritative store or model-call handle. Admission records
bind item role, content, source generation, request scope, secret classification,
verifier identity and expiry. Verified snapshots retain the complete cumulative
revocation frontier; successors cannot reset that frontier. Mandatory instruction,
schema and evidence groups are non-tradable floors. If a floor, exact serialized
payload or final provider request cannot fit, the applicable API refuses instead
of treating approximate registered costs as exact-tokenizer evidence.

- CTX-01: a well-formed admission record is insufficient unless the configured verifier accepts it; role/content/source/generation, request scope and secret classification cannot be rewritten after verification, cross-scope reuse is rejected, and a verifier-authenticated secret admission is rejected before compilation.
- CTX-02: a tiny context budget preserves mandatory fields or explicitly refuses compilation; final serializer framing overhead is also checked against the real token budget.
- CTX-03: compile-to-attach and attach-to-pre-dispatch revocation changes fail closed against a newer verified snapshot; snapshot scope/authority domain cannot drift, successor snapshots cannot remove a previously revoked admission, snapshot epoch/time cannot roll back, and admission is expired when `observed_unix_ms >= expires_unix_ms`.
- CTX-04: actual selected bytes must match compiled content digests, the final payload is tokenized after serialization, and provider invocation evidence whose `ephemeral_input_sha256` differs from that exact payload cannot receive a delivered receipt.
- CTX-05: canonical mandatory-group definitions are digest-bound even when two policies happen to select the same item set.
- CTX-06: a delivered receipt requires a valid canonical provider invocation/terminal receipt, independent provider-evidence verification, exact provider/model identity, exact payload binding, and provider-owned `ephemeral_input_witness_sha256` authenticated against the current pre-dispatch preparation. `Delivered` does not mean exactly-once external execution.
- CTX-07: revocation ids, mandatory references and raw candidate/realization bytes exceeding their native ceilings fail closed before packing or serialization.

These seven original oracles are retained with the source test suite. They are
source-level consistency checks, not measurements of the pilot target or a new
independent provider-owner qualification. Pilot capacities and latency targets
remain unmeasured until a target-host receipt records them. Native bounded arrays,
byte limits and checked arithmetic continue to enforce their declared ceilings.

## 11. Distinct proof formats in the 16d source union

Cargo and Bazel use `src/lib.rs`; the removed `src/root.rs` was a wrapper.
The public contracts below have separate byte layouts and receipt identities:

| Entry or namespace | Actual role and preserved boundary |
|---|---|
| Crate-root provider-request APIs | Preserve `CanonicalSerializedContextV2`, exact final request coverage, duplicate-realization rejection and detailed final-token-budget errors. |
| `provider_bound` | Preserve the current canonical-payload proof format and its existing Intelligence and Agentd callers. |
| `qualified_codec` | Preserve the current explicitly identified serializer/tokenizer codec contract. |
| `provider_bundle_v2` | Preserve the incoming canonical-bundle format, including its additional per-item content-digest field and original tokenizer, successor and receipt identities. It is not the root request format even where a textual format tag is shared. |
| `provider_request_compat_v2` | Preserve the source attachment-first error order and legacy `InvalidTokenCount` result for over-budget requests. Successful preparation delegates to the current validator; the root API retains its detailed budget error. |
| `CanonicalContextSourceV3` | A sealed, borrowed metadata view over validated root V2 canonical bytes. It is not a new payload format, a raw-byte decoder, delivery evidence or dispatch authority. |

No format is an interchangeable alias for another. The V3 constructor validates
the compilation and profile before bounded parsing; its original wrong-format,
ordering, overflow, content and redacted-Debug cases remain registered.
The source grouped `ContextDeliveryRequestV2` enters through
`observe_delivery_request_v2`, which delegates to the current independently
verified delivery observation. The compiler still performs no provider effect.

The incoming 54 direct test items and one complete property-test macro are
preserved, including eight bundle cases, nine V3 cases, four compatibility error
cases, 25 grouped-delivery cases and three delivery-evidence cases. This is a
static source mapping for the merge. The original combined package, strict checks
and concrete host acceptance must still complete for the actual final head.

## 12. Recovery, adapter ownership and acceptance

`ContextDeliveryPreparationV2::reopen_canonical_archive` is registered through
the existing preparation-archive module. It rejects unknown fields, a wrong
schema, invalid identities and mismatched restaged attachment, serialization or
profile. A reopened archive remains historical preparation evidence with deny-all
authority; it does not renew admission or manufacture a current provider receipt.

Admission, tokenizer, serializer and delivery-verifier implementations remain
explicit host trust boundaries. The runtime/provider owner consumes its own
current final-use authority immediately before physical dispatch and preserves
authenticated exact-attempt evidence for the independent verifier. A consistent
`Delivered` receipt is not a claim of exactly-once external execution.

Rollback restores compatible profiles and invalidates stale compiled state.
Immediate revocation and stop, all applicable external gates, operator acceptance,
independent activation, promotion and release remain separate requirements.
Neither this generator nor the static union review accepts its own product release.
