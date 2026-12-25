<!-- GENERATED FILE: edit MODULE_MANIFEST.json and run scripts/generate_context_compiler_module_docs.py --write. -->
# `context.compiler` technical development guide

## 1. Provenance and implementation state

- Module: `context.compiler`
- Reviewed base SHA: `78ad401a54d2da53a27ac9190553244e3d76caf4`
- Working branch: `integration/context-compiler-six-heads-20261210`
- Source manifest: `docs/modules/context.compiler/MODULE_MANIFEST.json`
- Canonical manifest SHA-256: `74abe29872b59b2b5eb7e18ca7a28c192acff2374703235ad58a6f8074a26749`
- Source fingerprint SHA-256: `0f93d01066fe3e4d496e001deaa7c9854ae46e39528b8cb6fd80ecadc0882f72`
- Work package: `CTX-1-CONTEXT-COMPILER` / `integration_in_progress`
- Generator: `scripts/generate_context_compiler_module_docs.py`

| Dimension | State | Evidence-based interpretation |
|---|---|---|
| Core implementation | **complete** | V2 compilation, verified admission, canonical byte coverage, typed snapshot successor, attachment, delivery preparation and provider evidence observation are implemented. |
| Product composition | **partial** | The registry/intelligence/Agentd path, durable stage owner, exact encoded-body observer, signed-source compiler and explicitly selected runtime callbacks are connected in source. These separate contracts are not yet one default serving and terminal path. |
| V2 provider closure | **incomplete** | Core enforces the exact encoded-body callback, while the explicit developer-payload runtime has its own identity and lifecycle. A host-pinned authority, qualified concrete tokenizer and sole-path full-request preparation/terminal composition remain open. |
| Current-head qualification | **absent** | No immutable qualification receipt for the exact branch head may be claimed before the qualification workflow completes. |

The state words above are deliberately independent. A complete core library does not imply that
the product host has supplied exact final-request bytes, a qualified tokenizer, durable terminal
composition, or a successful receipt for the current Git SHA.

## 2. Scope and trust boundary

`context.compiler` selects admitted context under a deterministic budget, verifies the realized
selected bytes, emits a canonical context payload, rechecks a monotonic admission snapshot
immediately before dispatch, and authenticates provider terminal evidence. It does not own network
I/O, provider credentials, model execution, or the provider-specific request encoder.

The strict V2 boundary treats admission verifiers, provider framing policies, exact tokenizers and
provider evidence verifiers as qualified host capabilities. Missing capabilities and identity
mismatches fail closed. Candidate-level registered token costs may guide preselection, but they are
not accepted as proof of the final provider request token count.

### Proof namespaces

The canonical IMPLEMENTATION_MAP.json retains the repository-wide inventory schema.
CONTRACT_MAP.json records the component-specific proof contracts and source identities.

| Namespace | Source | Contract |
|---|---|---|
| `crate root` | `codex-rs/hepta-context-compiler/src/provider_request.rs` | Existing provider-request encoding, proof domains, limits and public exports remain unchanged. |
| `provider_bound` | `codex-rs/hepta-context-compiler/src/provider_bound.rs` | Canonical context and full provider-request coverage have distinct proofs; consumers bind this namespace explicitly. |
| `qualified_codec` | `codex-rs/hepta-context-compiler/src/qualified_codec.rs` | Signed-source developer-payload compilation uses its own codec identities; its payload digest does not attest a full provider body. |

These contracts are not interchangeable aliases. The explicit developer-payload mode does not
claim complete provider-request coverage. Cargo and Bazel both compile the same `src/lib.rs`
extension entry; the unchanged prior runtime remains in its private compatibility module.

## 3. Authoritative source locations

The canonical operation inventory remains in IMPLEMENTATION_MAP.json, maintained by
scripts/hepta-implementation-maps.py. This generator owns CONTRACT_MAP.json, which records
the distinct proof contracts, caller bindings, source fingerprint and partial product boundary.
Neither map issues execution or activation authority.

The context.compiler developer slot remains within each host input ceiling, at most 999 bytes
and 999 tokens. Its typed Core fragment preserves the exact developer text. Core checks the
rendered UTF-8 byte charge, the bound source token count and any smaller model window; the
conservative byte charge is not a provider-tokenizer qualification receipt.

- `codex-rs/hepta-context-compiler`
- `codex-rs/hepta-intelligence/src/prompt_pipeline.rs`
- `codex-rs/hepta-intelligence/src/prompt_delivery.rs`
- `codex-rs/hepta-agentd/src/prompt_runtime.rs`
- `codex-rs/core/src/model_provider_policy`
- `codex-rs/hepta-context-compiler/src/provider_bound.rs`
- `codex-rs/hepta-context-compiler/src/provider_delivery.rs`
- `codex-rs/hepta-intelligence/src/provider_bound_prompt.rs`
- `codex-rs/hepta-agentd/src/provider_bound_prompt_runtime.rs`
- `codex-rs/codex-api/src/dispatch_metadata.rs`
- `codex-rs/codex-api/src/endpoint/responses.rs`
- `codex-rs/core/src/model_provider_policy/attempt_owner.rs`
- `codex-rs/ext/extension-api/src/contributors/model_provider_policy.rs`
- `codex-rs/hepta-prompt-registry`
- `codex-rs/hepta-agentd/src/provider_bound_prompt_stage.rs`
- `codex-rs/hepta-agentd/src/provider_bound_prompt_store.rs`
- `codex-rs/hepta-intelligence/src/prompt_product_v3.rs`
- `codex-rs/hepta-intelligence/src/prompt_product_v3_validation.rs`
- `codex-rs/hepta-intelligence/src/prompt_product_v3_tests.rs`
- `codex-rs/hepta-intelligence/Cargo.toml`
- `codex-rs/ext/hepta-prompt`
- `codex-rs/hepta-codex-adapter`
- `codex-rs/hepta-intelligence/src/qualified_prompt_context.rs`
- `codex-rs/hepta-intelligence/src/qualified_prompt_context_tests.rs`
- `codex-rs/hepta-agentd/src/provider_bound_prompt_runtime_tests.rs`
- `codex-rs/Cargo.lock`
- `MODULE.bazel.lock`
- `codex-rs/core/src/context/context_compiler_developer_policy.rs`
- `codex-rs/core/src/context/mod.rs`
- `codex-rs/ext/extension-api/src/contributors/model_provider_input.rs`
- `codex-rs/core/src/client.rs`
- `codex-rs/core/tests/suite/mod.rs`
- `codex-rs/core/tests/suite/model_provider_policy_http_developer.rs`

Public strict-path surface:

- `compile_v2`
- `record_canonical_serialization_v2`
- `build_attachment`
- `verify_typed_admission_snapshot_successor_v2`
- `prepare_delivery_from_successor_v2`
- `verify_provider_request_coverage_v2`
- `tokenize_verified_provider_request_v2`
- `observe_delivery`

## 4. End-to-end target sequence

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

The current product source reaches compilation, durable staging and the physical exact-encoded-body
provider-policy gate. The strict path intentionally remains marked **partial/incomplete** until
current authoritative admission is refreshed in that same pre-transport ceremony and Agentd makes
the resulting `ContextDeliveryReceiptV2` the sole durable terminal record.

## 5. Byte and digest identity model

| Object | Owner | Exact material | Digest / witness | Security meaning |
|---|---|---|---|---|
| canonical context bundle | context.compiler | Selected realized context items plus canonical envelope and item headers. | `CanonicalContextCoverageV2.payload_digest` | Every byte is covered; selected item bytes are exact and framing is compiler-owned. |
| prompt fragments | hepta-intelligence / ext.hepta-prompt | Developer-policy fragments projected from the canonical context for host composition. | `PromptRuntimeAttachmentV1.source_binding_digest` | Binds the product projection, but is not itself the complete provider request. |
| provider final request | provider host | Exact bytes submitted after all provider/model framing and request construction. | `VerifiedProviderRequestV2.request_digest` | Exact-tokenizer input; must contain one canonical context segment and only approved typed framing. |
| provider wire semantic digest | core model-provider policy | Secret-free canonical semantics of the physical provider send, excluding credentials and timing. | `ModelProviderInvocationInput.wire_semantic_sha256` | Binds transport semantics; it is not interchangeable with the final-request byte digest. |

These four identities must never be collapsed:

1. The canonical context bundle is a compiler-owned binary payload with complete segment coverage.
2. Prompt fragments are a product projection used during host composition.
3. The provider final request is the exact byte string submitted to the provider and tokenized.
4. The wire semantic digest binds canonical send semantics and is not a byte-for-byte request hash.

`verify_provider_request_coverage_v2` requires one and only one canonical-context segment. Every
other byte must belong to an approved typed-framing segment; offsets must be contiguous, nonempty
and cover the request exactly, and every segment digest is recomputed.

## 6. Core invariants

### 6.1 Admission and snapshot succession

- Admission records and snapshots are accepted only through a verifier identity.
- `VerifiedAdmissionSnapshotSuccessorV2` binds its predecessor digest and current verification
  digest.
- Reset snapshots, stale observation times, revocation-epoch rollback, revocation resurrection and
  authority-domain changes are rejected.
- `prepare_delivery_from_successor_v2` accepts the typed successor, not an unrelated independently
  verified snapshot.

### 6.2 Canonical serialization

- `CanonicalContextSerializerV2` is compiler-owned and deterministic.
- Its identity is derived from the canonical serializer domain, template digest and tool-schema
  digest.
- The payload contains a canonical envelope, typed item headers and exact selected item bytes.
- `CanonicalContextCoverageV2` covers byte zero through the final byte with no gaps or overlaps.
- Each selected item appears exactly once and carries its item ID, role and content digest.
- The low-level arbitrary prepared-payload pattern is not used by the strict API.

### 6.3 Exact final-request tokenization

`ProviderTokenizerIdentityV2` binds:

- provider identity;
- provider model identity;
- tokenizer binary digest;
- tokenizer version digest;
- vocabulary digest;
- normalization-policy digest.

`FinalProviderRequestTokenizationV2` additionally binds the final request digest, request coverage,
wire-semantic digest, model-profile digest, exact token count and exact request byte length. The
tokenizer identity digest must equal the profile tokenizer digest. A missing tokenizer, a digest
mismatch, zero tokens or a count above the model limit blocks dispatch.

### 6.4 Provider evidence and durability

The existing V2 observer validates `ProviderInvocationReceipt`, provider/model identity, exact
ephemeral input binding, provider witness and terminal disposition before minting
`ContextDeliveryReceiptV2`. Product completion requires Agentd to persist the preparation and
receipt as the sole serving/terminal path. A parallel V1 runtime digest may remain for migration,
but it is not sufficient to mark V2 provider closure complete.

## 7. Failure model

All strict APIs are fail-closed. Representative rejection classes are:

- unverified, stale, reset or rollback admission snapshots;
- selected-byte mismatch, duplicate realization or oversized content;
- noncanonical serializer identity;
- segment gaps, overlaps, digest mismatches or unapproved framing;
- provider/model/tokenizer identity mismatch;
- tokenizer failure, zero count or final-request budget overflow;
- provider receipt without an exact input binding or terminal evidence;
- any proof object carrying non-deny authority.

No error path silently falls back to approximate token counting.

## 8. Test strategy

The focused suite includes:

- canonical serializer golden behavior;
- Unicode, embedded control-byte and large-input cases;
- mutation-based adversarial payload and segment-map rejection;
- framing gap, overlap, duplicate-context and unapproved-kind rejection;
- tokenizer binary/version/vocabulary/normalization identity mismatch;
- final-request budget overflow;
- typed snapshot reset, rollback and revocation-frontier checks;
- deterministic generated-corpus property coverage;
- existing compile, attachment, delivery and provider-evidence tests.

## 9. Qualification and immutable receipt

Workflow: `.github/workflows/context-compiler-qualification.yml`

Artifact: `context-compiler-qualification-receipt`

Qualification commands:

1. `python3 scripts/generate_context_compiler_module_docs.py --check`
2. `python3 scripts/verify-context-compiler-truth.py`
3. `python3 -m unittest discover -s scripts -p context_compiler_qualification_tests.py`
4. `python3 -m unittest discover -s scripts -p test_hepta_implementation_maps.py`
5. `cargo fmt --all -- --check`
6. `just test --locked -p codex-hepta-context-compiler -p codex-hepta-prompt-registry -p codex-hepta-intelligence -p codex-hepta-agentd -p codex-hepta-prompt-extension -p codex-hepta-codex-adapter -p codex-api -p codex-extension-api -p codex-core --lib -E '(package(codex-core) & test(model_provider_policy::)) | !package(codex-core)' --test-threads 2 --retries 0`
7. `cargo clippy --locked -p codex-hepta-context-compiler --all-targets -- -D warnings`
8. `cargo clippy --locked -p codex-hepta-context-compiler -p codex-hepta-prompt-registry -p codex-hepta-intelligence -p codex-hepta-agentd -p codex-hepta-prompt-extension -p codex-hepta-codex-adapter -p codex-api -p codex-extension-api -p codex-core --lib`
9. `cargo deny --locked check bans licenses sources`
10. `cargo deny --locked check advisories`
11. `just bazel-lock-check`
12. `bazel test --jobs=2 //codex-rs/hepta-context-compiler:all //codex-rs/ext/hepta-prompt:all //codex-rs/hepta-codex-adapter:all --test_output=errors`
13. `python3 scripts/hepta-readiness.py verify`
14. `python3 scripts/hepta-docs.py verify`

The workflow writes a JSON receipt that is bound to `GITHUB_SHA`, records every command and exit
status, hashes the generated truth set, and uploads the receipt even on failure. Documentation must
continue to say `currentHeadQualification: absent` until an exact-head artifact shows every required
command succeeded.

## 10. Known open product items

- Move admission issuance and current revocation snapshots to a construction-closed registry authority owner.
- Select and independently qualify the concrete provider/model tokenizer executable and artifacts.
- Run prepare_delivery_from_successor_v2 from the exact-body pre-transport callback, not only before staging.
- Make ContextDeliveryReceiptV2 the sole durable terminal accounting path and reconcile Indeterminate attempts.
- Feature-gate the V1 runtime path after strict-path product qualification.
- Produce exact-head, synthetic-merge, target-host benchmark and independent security-review evidence.

## 16. V8.2 pre-coding implementation-readiness overlay

This generated guide retains the repository-wide readiness overlay for `context.compiler`.
The canonical [parallel development plan](../../readiness/PARALLEL_DEVELOPMENT.md) and
[source baseline policy](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md) define the
module's lane, owned contracts, required fixtures, fallback and rollback. The
[module execution dossier](../../../qualification/module-execution-dossiers/detail/context.compiler.md)
records this module's current source composition and outstanding qualification requirements.

These navigation bindings do not turn source presence into runtime acceptance. Ordinary authorized
repository work does not require a separately issued runtime envelope; any actual runtime admission
still checks its current source receipt, contract/readiness binding, expiry and authority delta.
Activation, independent acceptance, promotion and release retain their separate evidence gates.

## 17. Source implementation receipt

- Canonical manifest: `docs/modules/context.compiler/MODULE_MANIFEST.json`.
- Manifest SHA-256: `74abe29872b59b2b5eb7e18ca7a28c192acff2374703235ad58a6f8074a26749`.
- Current source fingerprint SHA-256: `0f93d01066fe3e4d496e001deaa7c9854ae46e39528b8cb6fd80ecadc0882f72`.
- [Contract map](CONTRACT_MAP.json): exact source objects, proof namespaces and product callers.
- [Implementation map](IMPLEMENTATION_MAP.json): repository operation inventory and source observations.
- Qualification workflow: `.github/workflows/context-compiler-qualification.yml`.
- Expected immutable receipt artifact: `context-compiler-qualification-receipt`.

This receipt is source navigation evidence. The generated maps and a workflow definition do not
prove that the current candidate passed execution qualification. Product composition remains
`partial`, V2 provider closure remains
`incomplete`, and current-head qualification remains
`absent`. The source record grants no deployment,
external-effect, activation or release authority.

## 18. Source16d consolidation and current routes

The generated Current truth set remains authoritative for the crate-root provider-request APIs, `provider_bound` and `qualified_codec`. The original manifest status remains `productComposition: partial`, `v2ProviderClosure: incomplete` and `currentHeadQualification: absent`. Restoring its manifest also restores the original four-output generator and its exact `--check` gate.

| Registered entry | Preserved contract |
|---|---|
| `codex-rs/hepta-context-compiler/src/lib.rs` | Current root request, canonical payload and qualified codec APIs keep their distinct proof identities. |
| `provider_bundle_v2` and `provider_request_compat_v2` | Explicit incoming bundle layout and attachment-first compatibility error order; these do not replace the Current root validators. |
| `source16d_product` and `source16d_serialization` | Explicit Source DTOs and validation of segments captured from the same real serialization. The original Current tokenizer, attachment and preparation validation still runs. |
| Intelligence `prompt_source16d_v1` and `authenticated_prompt_source16d_v1` | Source consumers retain their original nominal types; preparation identity is not an authority witness or a Current delivery receipt. |
| Extension `v3` staging | Available metadata and durable staging are retained. The historical missing physical-send bridge fails closed; this merge does not create that bridge or a new durable format. |

The source anchor in the generated documents identifies inspected bytes. It is not a successful receipt for the final clean commit. The complete incoming guide below is a dated parent record, including its original API names, numerical limits and open work; its older claims do not change the status matrix above.

### Retained incoming parent guide

The following fenced text is the complete guide from Source commit
`16d1daa65192b152b232d3536f0a87d1fea7b11f`, at `docs/modules/context.compiler/TECHNICAL.md`.
Its original UTF-8 bytes have SHA-256 `29ea675eed27ded32c3fc27c6293ab02cb9fb839352a81f5a0a67111f3a5ae51`. The fence marks an
unaltered historical parent, including its original status, branch names and
commands; the current route decisions above govern the consolidated code.

~~~~~markdown
# context.compiler technical development guide

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `context.compiler`

**Owner:** `intelligence-platform`

**Deputy:** `security-authority`

**Lifecycle:** `target`

**Source status:** `existing_bound`

**Bootstrap work package:** `CTX-1-CONTEXT-COMPILER`

This stable document is the implementation guide for `context.compiler`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Compile bounded, source-aware model context while keeping untrusted evidence distinct from trusted instruction.

The primary owner `intelligence-platform` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `security-authority` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `domain`, kind `compiler`, state model `stateless_runtime` and architecture role `intervention_policy` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `codex-rs/hepta-context-compiler`

Existing declared roots at this exact source snapshot:

- `codex-rs/hepta-context-compiler`

Non-authoritative implementation evidence roots:

None.

Declared roots not yet present:

None.

`existing_bound` is a source-location fact: the declared roots exist. The source and test references below identify what can be inspected and invoked; only exact-candidate execution receipts establish that the checks passed. This status does not establish runtime composition, operator acceptance, selection, promotion or release. Any source move updates `MODULES.json`, `SOURCE_BINDINGS.json` and this guide together.

### Native source and scope

The registered primary source is [codex-rs/hepta-context-compiler/src/lib.rs](../../../codex-rs/hepta-context-compiler/src/lib.rs). V1 compatibility surfaces include `CompilationRequest`, `ContextCompilationReceipt`, `CompilationRequirementsV1`, `compile`, `compile_candidate_bound` and `compile_with_requirements`. The normative verified V2 surface is implemented in [src/v2.rs](../../../codex-rs/hepta-context-compiler/src/v2.rs) and includes `verify_admission_snapshot_v2`, `verify_admission_snapshot_successor_v2`, `verify_admission_v2`, `compile_v2`, `record_serialization`, `build_attachment`, `prepare_delivery_v2` and `observe_delivery`, typed admission snapshots/evidence, exact-tokenizer and serializer adapters, an opaque pre-dispatch safety witness, and provider-invocation evidence validation. The implementation map uses strict module-local source provenance anchored at commit `1ab65444213e47617d16b7fd03f6e141c4a8a400` / tree `ce640923f09262b664856da31369ae6b3d5fbc1c`; verification checks that anchor identity, ancestry and mapped-source/test drift. Source presence still does not prove product composition, independent qualification or provider execution. Read the [current native implementation](../../../qualification/module-execution-dossiers/detail/context.compiler.md#8-current-native-implementation) alongside the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/context.compiler.md).

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `platform.types`
- `platform.wire`
- `cognitive.read`
- `prompt.optimizer`
- `intuition.policy`

Authoritative write domains:

None.

Explicitly denied capabilities:

- `raw_secret`
- `unverified_fact_as_instruction`
- `model_call`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

The bounded components are:

- `admission record/snapshot verifier boundary`
- `input normalizer`
- `constraint validator`
- `deterministic compiler`
- `mandatory-group provenance binder`
- `selected-byte realization validator`
- `profile-bound serializer and exact tokenizer boundary`
- `attachment revocation revalidator`
- `provider-invocation evidence validator and terminal delivery receipt emitter`
- `digest and receipt emitter`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

### Normative verified V2 execution path

The V2 source path is deliberately stronger than a digest-only receipt chain:

1. `ContextAdmissionSnapshotV2` is authenticated by a `ContextAdmissionVerifierV2`, producing a non-forgeable-by-struct-literal `VerifiedAdmissionSnapshotV2`. The snapshot is bound to request scope and authority domain, declares a complete cumulative revocation set and is bounded to 4096 revoked admission ids. `verify_admission_snapshot_successor_v2` binds the predecessor snapshot and rejects scope/domain drift, frontier rollback and removal of any previously revoked admission; an oversized cumulative set fails closed rather than pruning history.
2. Every candidate, including evidence, carries `VerifiedAdmissionV2` bound to item id, role, content/source/generation digests, request scope, authority domain, verifier-authenticated secret classification, verifier identity, expiry and the snapshot/revocation epoch at which it was verified. Secret status is not a candidate-side caller boolean, and a verified admission classified as secret is rejected before compilation. A trusted instruction is not represented by a caller-supplied admission digest.
3. `TokenizationReceiptV2::from_exact_bytes` invokes an `ExactTokenizerV2` over actual candidate bytes and binds the tokenizer identity from the exact model profile.
4. `compile_v2` requires one scope, authority-domain and admission-verifier identity for the request, preserves non-tradable trusted/schema floors, canonicalizes mandatory groups and includes `mandatory_groups_digest` in the compilation receipt. Mandatory-group references are bounded to 4096 in aggregate.
5. `record_serialization` consumes the actual selected item bytes, verifies every byte sequence against the selected content digest, invokes the profile-bound serializer, hashes the resulting final payload and then invokes the exact tokenizer over those final payload bytes. Final framing/tool/template overhead therefore counts against the real token budget.
6. `build_attachment` requires a freshly verified admission snapshot and rechecks every selected admission for verifier identity, monotonic snapshot/epoch, expiry and revocation before attachment. Admission expiry is exclusive: a snapshot observed exactly at `expires_unix_ms` is already expired.
7. `prepare_delivery_v2` revalidates again at the pre-dispatch boundary, rejects snapshot epoch or observation-time rollback relative to attachment, and emits a construction-closed `ContextDeliveryPreparationV2` binding the exact payload, provider/model profile and current admission snapshot. The runtime/provider owner performs the physical request and must bind the exact payload SHA-256 into `ProviderRequestBinding.ephemeral_input_sha256`. The existing `ephemeral_input_witness_sha256` remains a provider-owned exact-attempt witness; it is not redefined as `SHA256(ContextDeliveryPreparationV2)`. `observe_delivery` requires that witness to be present and passes the canonical `ProviderInvocationReceipt` together with the current preparation to an independent `ContextProviderDeliveryVerifierV2`, which must authenticate the provider-owned witness/preparation linkage. The compiler directly checks exact payload, provider/model, attempt/terminal and evidence lineage before emitting `ContextDeliveryReceiptV2`. The compiler itself never opens a provider/network/model effect boundary. `ContextCompilationReceiptV2`, `CompiledContextV2`, `SerializedContextV2`, `ContextSerializationReceiptV2`, `ContextAttachmentV2`, `ContextDeliveryPreparationV2` and `ContextDeliveryReceiptV2` are construction-closed outside this module; callers cannot bypass `compile_v2`, exact serialization/tokenization or current-revocation checks by synthesizing proof structs.

The admission verifier, serializer, tokenizer and provider-evidence verifier are explicit trusted adapter seams. Their digest identities are evidence inputs, not authority grants. A malicious or incorrectly configured adapter is outside the compiler's pure-algorithm proof and must be qualified by the owning integration. The actual runtime/provider adapter must independently satisfy the repository's final-use authority contract; this module never mints or consumes provider authority. V1 APIs remain compatibility source surfaces and do not satisfy this V2 proof chain.

### Multiscale DecisionCell integration target

Compile approved cell/organ observations with source and truncation provenance under the same tokenizer and context budget. Treat model messages as evidence/advice, never new authority. Bind the actually delivered content and effective model bundle so training cannot attribute an undelivered intervention to an outcome.

Required targeted tests: truncation accounting, stale evidence, tokenizer mismatch and compiled-versus-delivered identity.

The shared contract and record design are in
[DecisionCell mechanics](../../learning/NEURAL_BIOMIMICRY_SPEC.md);
[organ composition](../../cns/TECHNICAL.md) defines the stable outer boundary.
This target does not change the current native implementation, source status or
product/activation evidence recorded below. No existing wire version is redefined.

### Capacity, depth and learning evidence target

Preserve task-relevant approved representations or owner-readable references rather than silently collapsing all information into labels. Bound and record truncation, tokenizer equivalence, compression and reread costs. Typed/scoped inputs do not by themselves imply sufficient information.

Detailed conditions are in [Cell expressivity](../../learning/NEURAL_BIOMIMICRY_SPEC.md)
and [learning experiments](../../learning/CAUSAL_LONGITUDINAL_SPEC.md). This is a
planned integration requirement, not a change to source or product status.

### Shared-experience and isolated-Agent integration target

Construct context independently from the local objective, local state and purpose-authorized shared evidence. Bind actual delivered records and truncation; another Agent context, instructions, credential environment or stale cache is not a permissible implicit input. Artifact-only experiments exclude hidden retrieval paths.

The target [HNMF contract](../../hnmf/TECHNICAL.md) and
[migration sequence](../../hnmf/MIGRATION.md#7a-shared-experience-delivery-through-existing-owners)
retain current source, wire and capability states.

## 5. Contracts, ports and compatibility

Produced registered contracts:

- `ContextCompilationReceiptV1` (compatibility surface)
- `ModulePort::context.compiler::intelligence.control`

Source-local V2 proof types such as `ContextCompilationReceiptV2`, `ContextSerializationReceiptV2`, `ContextAttachmentV2`, `ContextDeliveryPreparationV2` and `ContextDeliveryReceiptV2` are Rust API artifacts, not separately registered wire contracts in `docs/contracts/CONTRACTS.json`. The normative verified V2 compiler-to-runtime handoff is deliberately in-process and typed; V2 proof objects and payload bytes do not cross `platform.wire`. The registered `hepta.context-compilation-receipt.v2` framing remains a compatibility transport for legacy V1 receipt semantics and now admits only canonical producer `context.compiler`; it must not be interpreted as the verified V2 proof chain.

Consumed contracts:

- `IntuitionDecisionReceiptV1`
- `ModulePort::cognitive.read::context.compiler`
- `ModulePort::intuition.policy::context.compiler`
- `ModulePort::platform.types::context.compiler`
- `ModulePort::platform.wire::context.compiler`
- `ModulePort::prompt.optimizer::context.compiler`
- `ObjectiveFunctionV1`
- `PromptExerciseDecisionV1`
- `PromptPortfolioReceiptV1`
- `PromptPricingReceiptV1`
- `PromptRealizationV1`
- `RunStartSnapshotV1`

Critical protocol schemas:

- `ContextCompilationReceiptV1`
- `IntuitionDecisionReceiptV1`
- `ObjectiveFunctionV1`
- `PromptExerciseDecisionV1`
- `PromptPortfolioReceiptV1`
- `PromptPricingReceiptV1`
- `PromptRealizationV1`
- `RunStartSnapshotV1`

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

Rust types and canonical JSON represent identical semantics. Tests cover round trips, maximum bounds, missing fields, unknown fields, invalid enums, canonical ordering and digest stability. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

None.

Read-only data dependencies:

None.

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

The [current native implementation](../../../qualification/module-execution-dossiers/detail/context.compiler.md#8-current-native-implementation) identifies the actual state owner, in-memory versus persistent surfaces, and lock/transaction boundary. Use that implementation scope when composing the module; target state-machine operations are identified in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/context.compiler.md).

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

## 8. Failure semantics, recovery and rollback

Use the error/recovery path linked by the [current native implementation](../../../qualification/module-execution-dossiers/detail/context.compiler.md#8-current-native-implementation) and the module-specific fault cases in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/context.compiler.md). A source library or fixture cannot stand in for an unimplemented durable recovery or external reconciler.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

## 9. Security, privacy and threat controls

Owned threat entries:

- `context_secret_leak`
- `prompt_position_truncation`
- `untrusted_content_role_escalation`

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/context.compiler.md) specifies this module's algorithm, pilot ceilings and capacity fixtures. Native verified-V2 hard ceilings are 4096 candidates, 256 mandatory groups, 4096 aggregate mandatory references, 4096 cumulative revoked admission ids, 1 MiB raw bytes per candidate/realization, 16 MiB aggregate realized bytes, 1,000,000 context tokens and 16 MiB final serialized payload. Exceeding a hard ceiling fails closed. Those ceilings are not target-host measurements; stricter product profiles may lower them. Current native limits belong to [codex-rs/hepta-context-compiler/src/lib.rs](../../../codex-rs/hepta-context-compiler/src/lib.rs) and the linked implementation components.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host.

## 11. Observability and operations

Stateless context compiler, embedded before the physical App Server request. The verified V2 path reserves mandatory groups, binds their canonical provenance, rejects insufficient candidate or final serialized budgets, validates the exact selected bytes used for realization, tokenizes the actual final payload, revalidates current admission/revocation at attachment and again when creating the pre-dispatch safety witness, and validates canonical provider invocation/terminal evidence after the runtime owner performs the request. A compilation, attachment or preparation receipt alone is not a provider-send receipt. Production qualification must prove that the runtime/provider owner consumes current final-use authority, carries the exact payload into its provider binding, derives the provider-owned exact-attempt witness under the real provider policy, and lets the independent delivery verifier authenticate that witness against the current preparation plus persisted provider observation.

Current operating and state-format references:

- [codex-rs/hepta-context-compiler/MANDATORY_CONTEXT.md](../../../codex-rs/hepta-context-compiler/MANDATORY_CONTEXT.md).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Current focused test sources (source references, not pass receipts):

- [codex-rs/hepta-context-compiler/src/v2_tests.rs](../../../codex-rs/hepta-context-compiler/src/v2_tests.rs); cases cover verifier rejection of otherwise well-formed admission records, scope/authority-domain binding, cumulative revocation no-resurrection, revocation/mandatory/raw-byte ceiling rejection, role-binding confusion, compile-to-attach revocation TOCTOU, actual realization-byte mismatch, exact final-payload tokenization including framing overhead, mandatory-group provenance binding, transport payload mismatch, and revocation after attachment but before delivery.
- [codex-rs/hepta-context-compiler/src/candidate_bound_tests.rs](../../../codex-rs/hepta-context-compiler/src/candidate_bound_tests.rs); compatibility case: `omitted_content_is_bound_without_changing_legacy_compilation`.
- [codex-rs/hepta-context-compiler/src/lib_tests.rs](../../../codex-rs/hepta-context-compiler/src/lib_tests.rs); compatibility case: `evidence_never_becomes_instruction`.

In `codex-rs`, run `just test -p codex-hepta-context-compiler`. The command is a test invocation, not a stored result. Inspect the exact-candidate output for passes, failures and skips. The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/context.compiler.md) separately labels target acceptance designs.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

## 13. Implementation sequence and work packages

Applicable work packages:

- `CTX-1-CONTEXT-COMPILER`

The bootstrap package is `CTX-1-CONTEXT-COMPILER`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. For the verified V2 path this includes verifier-produced typed admission evidence, scope/authority-domain-bound complete cumulative revocation snapshots with no-resurrection successor checks, bounded mandatory/revocation/raw-byte inputs, canonical mandatory-group provenance, selected-byte realization checks, final-payload exact tokenization, attach/pre-dispatch revocation checks, an opaque dispatch witness, canonical producer admission on the compatibility wire surface and canonical provider-invocation evidence validation. Product caller composition, authoritative admission-verifier qualification, exact tokenizer/serializer qualification, runtime provider-owner authority wiring, provider-owned attempt-witness/preparation verification, independent provider-evidence verification, independent acceptance, activation and release remain separate evidence gates.

## 14. Activation, compatibility and retirement

Activation composes a named product caller through registered ports and verifies authority, configuration, resource and failure behavior. Shadow and qualification callers are not production callers. Source-complete modules remain inactive until activation predecessors and evidence gates pass.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition requires a named caller. Qualification requires current exact-candidate evidence. Acceptance, selection, promotion and release are separate externally governed states.

For `context.compiler`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `CTX-1-CONTEXT-COMPILER`

- State: `planned`; priority: `2`; parallel class: `contract_coordinated`.
- Owner/deputy: `intelligence-platform` / `security-authority`.
- Allowed write paths:
- `codex-rs/hepta-context-compiler/**`
- Development predecessors:
- `OBJ-1-OBJECTIVE-COMPILER`
- `PIM-2-PROMPT-PRICING-PORTFOLIO-SHADOW`
- `INT-1-CALIBRATED-INTUITION-POLICY`
- Activation predecessors:
- `OBJ-1-OBJECTIVE-COMPILER`
- `PIM-2-PROMPT-PRICING-PORTFOLIO-SHADOW`
- `INT-1-CALIBRATED-INTUITION-POLICY`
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

The canonical readiness overlay binds `context.compiler` to primary lane `LANE-C-MEMORY`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)

Owned readiness protocols:

- None.

Consumed readiness protocols:

- None.

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

## 17. Source implementation receipt

The bootstrap source-location obligation for `context.compiler` is implemented by work package `CTX-1-CONTEXT-COMPILER` in:

- `codex-rs/hepta-context-compiler`

The source candidate is checked by `.github/workflows/hepta-consolidated-source.yml`, including closed-world inventory, package tests, all-target compilation, strict Clippy and clean tracked state. This receipt is source implementation evidence only. It grants no runtime, production-writer, model-provider, external-effect, independent-acceptance, selection, promotion, merge or release authority.
~~~~~
