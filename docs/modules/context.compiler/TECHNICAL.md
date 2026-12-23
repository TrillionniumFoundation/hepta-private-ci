<!-- GENERATED FILE: edit MODULE_MANIFEST.json and run scripts/generate_context_compiler_module_docs.py --write. -->
# `context.compiler` technical development guide

## 1. Provenance and implementation state

- Module: `context.compiler`
- Reviewed base SHA: `78ad401a54d2da53a27ac9190553244e3d76caf4`
- Working branch: `integration/context-compiler-six-heads-20261210`
- Source manifest: `docs/modules/context.compiler/MODULE_MANIFEST.json`
- Canonical manifest SHA-256: `62e32451fe28f69fd9b214a42fff42d53b19b1d5d13ddfbedee2d543cde4ee0d`
- Source fingerprint SHA-256: `2dc32d8726acb9775caa266ec732cebf7f710801c8e544533e4a29ec16ba64ef`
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
- Manifest SHA-256: `62e32451fe28f69fd9b214a42fff42d53b19b1d5d13ddfbedee2d543cde4ee0d`.
- Current source fingerprint SHA-256: `2dc32d8726acb9775caa266ec732cebf7f710801c8e544533e4a29ec16ba64ef`.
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
