<!-- GENERATED FILE: edit MODULE_MANIFEST.json and run scripts/generate_context_compiler_module_docs.py --write. -->
# `context.compiler` current product path

## Current status

| Dimension | State | Evidence-based interpretation |
|---|---|---|
| Core implementation | **complete** | V2 compilation, verified admission, canonical byte coverage, typed snapshot successor, attachment, delivery preparation and provider evidence observation are implemented. |
| Product composition | **partial** | The registry/intelligence/Agentd path, durable stage owner, exact encoded-body observer, signed-source compiler and explicitly selected runtime callbacks are connected in source. These separate contracts are not yet one default serving and terminal path. |
| V2 provider closure | **incomplete** | Core enforces the exact encoded-body callback, while the explicit developer-payload runtime has its own identity and lifecycle. A host-pinned authority, qualified concrete tokenizer and sole-path full-request preparation/terminal composition remain open. |
| Current-head qualification | **absent** | No immutable qualification receipt for the exact branch head may be claimed before the qualification workflow completes. |

- Manifest SHA-256: `41eb3bffa1d2f2296079dc05bf401ad3aa5b14387e29c34ff7455a8d394177e2`
- Source fingerprint SHA-256: `c48de9e7580dc7bffd639bf0630b507aa2a12a2956c7669612ee5798bf130e51`
- Source objects in fingerprint: `105`
- Work package: `CTX-1-CONTEXT-COMPILER` / `integration_in_progress`

## Actual product callers

| Phase | Source | Symbol | Current state |
|---|---|---|---|
| registry compile | `codex-rs/hepta-intelligence/src/prompt_delivery.rs` | `compile_prompt_registry_v2` | legacy-compatible source composed |
| strict canonical compile | `codex-rs/hepta-intelligence/src/provider_bound_prompt.rs` | `prepare_provider_bound_prompt_v2` | source composed; not yet the default ingress |
| named product owner | `codex-rs/hepta-agentd/src/prompt_runtime.rs` | `AgentdPromptPipelineOwner` | legacy compile/stage owner active |
| strict durable stage | `codex-rs/hepta-agentd/src/provider_bound_prompt_runtime.rs` | `AgentdProviderBoundPromptRuntimeV2` | durable source composed; not sole serving owner |
| exact encoded body | `codex-rs/core/src/model_provider_policy/attempt_owner.rs` | `LeaseFinalRequestObserver` | physical pre-transport gate composed |
| provider lease ABI | `codex-rs/ext/extension-api/src/contributors/model_provider_policy.rs` | `observe_final_request` | exact-body callback composed |
| V2 terminal observation | `codex-rs/hepta-context-compiler/src/provider_delivery.rs` | `observe_provider_bound_delivery_v2` | source composed; terminal product adapter remains partial |
| legacy compile and stage | `codex-rs/hepta-agentd/src/prompt_runtime.rs` | `compile_and_stage` | existing product path retained |
| qualified signed-source compile | `codex-rs/hepta-intelligence/src/qualified_prompt_context.rs` | `compile_qualified_v3` | explicit public path; requires host-pinned authority and tokenizer capabilities |
| explicit runtime selection | `codex-rs/ext/hepta-prompt/src/lib.rs` | `new_context_compiler_v2` | opt-in per-host mode; legacy constructor retains existing behavior |
| qualified runtime lifecycle | `codex-rs/ext/hepta-prompt/src/context_runtime_v2_extension.rs` | `install_context_compiler_runtime_v2` | prepare, final-use, dispatch-claim and terminal callbacks connected |
| developer payload final use | `codex-rs/core/src/model_provider_policy/ephemeral_input.rs` | `prepare_ephemeral_model_input` | new developer-policy source requires a final-use guard; existing source limits retained |

## Actual call graph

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

The physical exact-body observer is now present. The remaining architectural distinction is that
strict compilation/staging is not yet the default sole path and the current admission snapshot plus
V2 terminal receipt are not yet both resolved inside the same provider-attempt lifecycle.

## Proof namespaces

The canonical IMPLEMENTATION_MAP.json retains the repository-wide inventory schema.
CONTRACT_MAP.json records the component-specific proof contracts and source identities.

| Namespace | Source | Contract |
|---|---|---|
| `crate root` | `codex-rs/hepta-context-compiler/src/provider_request.rs` | Existing provider-request encoding, proof domains, limits and public exports remain unchanged. |
| `provider_bound` | `codex-rs/hepta-context-compiler/src/provider_bound.rs` | Canonical context and full provider-request coverage have distinct proofs; consumers bind this namespace explicitly. |
| `qualified_codec` | `codex-rs/hepta-context-compiler/src/qualified_codec.rs` | Signed-source developer-payload compilation uses its own codec identities; its payload digest does not attest a full provider body. |

`productionImplementation: false` remains explicit: prepare_delivery_v2 and the canonical
ProviderInvocationReceipt/observe_delivery chain are implemented APIs, but their sole-path
composition in the physical pre-send callback and durable terminal owner is not claimed here.

## Concrete adapter truth

- **admissionVerifier:** SignedAdmissionVerifierV2 verifies record and snapshot signatures with the official Ed25519 verifier. The qualified host must pin the issuer key; the verifier does not create an independent authority owner.
- **tokenizer:** Strict APIs tokenize actual canonical/final bytes and bind provider/model/binary/version/vocabulary/normalization identities; a concrete independently qualified production executable is not yet selected.
- **serializer:** The existing root provider-request codec, provider_bound canonical full-request family, and qualified_codec developer-payload family retain separate identities and digest domains.
- **providerRequest:** Core observes the exact encoded body immediately before transport and fails closed when a required observer is absent.
- **deliveryEvidence:** Canonical provider receipt validation exists; Agentd has not yet made the V2 receipt the sole durable terminal record.
- **runtimeMode:** PromptRuntimeHost::new preserves the legacy path. new_context_compiler_v2 explicitly selects a developer-payload lifecycle; it does not itself establish full provider-body coverage or default activation.
- **durablePayload:** Provider-bound durable schema 2 stores identities, digest and length, claims, and terminal state. Raw provider bytes remain in controlled memory; unclaimed recovery requires exact identity revalidation and claimed attempts require reconciliation.

## Supported roles

| Registry role | Product state |
|---|---|
| `DeveloperInstruction` | supported by the current runtime projection |
| `SystemInstruction` | fail closed: no exact typed provider slot |
| `UserTemplate` | fail closed: no exact typed provider slot |
| `ToolSchemaFragment` | fail closed: no exact typed provider slot |

Unsupported roles remain fail closed. They must not be silently projected into the developer slot.

## Legacy path

- Current state: compatibility path still compiled and currently active
- Cutover condition: Enable the strict path by default only after authoritative admission, exact-body pre-dispatch preparation and V2 terminal persistence are composed and qualified.

Legacy V1 receipts are compatibility evidence only and are never promoted into the V2 proof chain.

## Proof steps not yet closed

1. Move admission issuance and current revocation snapshots to a construction-closed registry authority owner.
2. Select and independently qualify the concrete provider/model tokenizer executable and artifacts.
3. Run prepare_delivery_from_successor_v2 from the exact-body pre-transport callback, not only before staging.
4. Make ContextDeliveryReceiptV2 the sole durable terminal accounting path and reconcile Indeterminate attempts.
5. Feature-gate the V1 runtime path after strict-path product qualification.
6. Produce exact-head, synthetic-merge, target-host benchmark and independent security-review evidence.

This document records source composition only. It grants no independent acceptance, activation,
promotion or release authority.
