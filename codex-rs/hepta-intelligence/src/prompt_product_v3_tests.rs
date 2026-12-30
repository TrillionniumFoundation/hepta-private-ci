use super::*;
use crate::prompt_delivery::tests::admitted_registry;
use crate::prompt_delivery::tests::canonical_selection;
use crate::prompt_delivery::tests::revoke_registry;

struct ByteExactTokenizer {
    identity: PromptTokenizerIdentityV3,
}

impl PromptExactTokenizerV3 for ByteExactTokenizer {
    fn identity(&self) -> PromptTokenizerIdentityV3 {
        self.identity.clone()
    }

    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, String> {
        u64::try_from(bytes.len()).map_err(|_| "token_count_overflow".to_owned())
    }
}

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid id: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn tokenizer(tuple: &PromptModelTupleV2) -> ByteExactTokenizer {
    ByteExactTokenizer {
        identity: PromptTokenizerIdentityV3 {
            tokenizer_digest: tuple.tokenizer_digest,
            binary_digest: digest("tokenizer-binary:v1"),
            vocabulary_digest: digest("tokenizer-vocabulary:v1"),
            normalization_policy_digest: digest("tokenizer-normalization:v1"),
            version: "byte-exact-test-v1".to_owned(),
        },
    }
}

fn profile(tuple: &PromptModelTupleV2) -> PromptExecutionProfileV3 {
    PromptExecutionProfileV3 {
        provider_id: "provider:test".to_owned(),
        provider_revision: "provider-revision:v1".to_owned(),
        provider_model: tuple.model_id.as_str().to_owned(),
        model_revision: tuple.model_version.clone(),
        tokenizer: tokenizer(tuple).identity(),
        serializer_revision: "canonical-json:v3".to_owned(),
        template_digest: tuple.template_digest,
        template_revision: "template:v1".to_owned(),
        tool_schema_digest: tuple.tool_schema_digest,
        tool_schema_revision: "tool-schema:v1".to_owned(),
        maximum_context_tokens: 16_384,
    }
}

fn request(tuple: &PromptModelTupleV2, token_budget: u64) -> PromptRegistryCompilationRequestV3 {
    PromptRegistryCompilationRequestV3 {
        compilation_id: id("compilation:prompt:v3"),
        serialization_id: id("serialization:prompt:v3"),
        attachment_id: id("attachment:prompt:v3"),
        registry_model_tuple: tuple.clone(),
        execution_profile: profile(tuple),
        now_unix_ms: 100,
        token_budget,
        truncation_policy_digest: digest("truncation:v3"),
    }
}

#[test]
fn canonical_product_counts_actual_final_payload_bytes() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let root = temporary.path().join("registry");
    let raw = b"Inspect evidence before mutation.";
    let (registry, tuple, _authority, _key, _grant_now) = admitted_registry(&root, raw);
    let selected = canonical_selection(&registry, &tuple, 100);
    let output = compile_prompt_registry_v3(
        &registry,
        &selected.portfolio,
        &selected.exercise_request,
        request(&tuple, 16_384),
        &tokenizer(&tuple),
    )
    .expect("canonical V3 compilation");

    assert_eq!(
        output.serialized_context.receipt().serialized_token_count(),
        u64::try_from(output.payload().len()).expect("payload length")
    );
    assert!(
        output.serialized_context.receipt().serialized_token_count()
            > u64::from(selected.portfolio.selected[0].realization.token_cost)
    );
    let text = std::str::from_utf8(output.payload()).expect("canonical UTF-8");
    assert!(text.contains(CANONICAL_BUNDLE_SCHEMA));
    assert!(text.contains("developer_instruction"));
    assert!(text.contains("Inspect evidence before mutation."));
    output.validate().expect("valid output");
}

#[test]
fn final_canonical_framing_must_fit_real_budget() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let root = temporary.path().join("registry-budget");
    let raw = b"Bound instruction";
    let (registry, tuple, _authority, _key, _grant_now) = admitted_registry(&root, raw);
    let selected = canonical_selection(&registry, &tuple, 100);
    let error = compile_prompt_registry_v3(
        &registry,
        &selected.portfolio,
        &selected.exercise_request,
        request(&tuple, u64::try_from(raw.len()).expect("length")),
        &tokenizer(&tuple),
    )
    .expect_err("canonical framing must exceed raw-only budget");
    assert!(matches!(
        error,
        PromptProductV3Error::Context(ContextCompilerV2Error::SerializedTokenBudgetExceeded { .. })
    ));
}

#[test]
fn revocation_between_attachment_and_send_prevents_preparation() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let root = temporary.path().join("registry-revoke");
    let (mut registry, tuple, authority, key, grant_now) =
        admitted_registry(&root, b"Bound instruction");
    let selected = canonical_selection(&registry, &tuple, 100);
    let output = compile_prompt_registry_v3(
        &registry,
        &selected.portfolio,
        &selected.exercise_request,
        request(&tuple, 16_384),
        &tokenizer(&tuple),
    )
    .expect("canonical V3 compilation");
    revoke_registry(&mut registry, &authority, &key, grant_now);

    let error = prepare_prompt_delivery_v3(&registry, &output, 200, id("preparation:prompt:v3"))
        .expect_err("revoked selection must not prepare");
    assert!(matches!(error, PromptProductV3Error::Registry(_)));
}

#[test]
fn debug_output_redacts_raw_prompt_bytes() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let root = temporary.path().join("registry-debug");
    let secret_marker = "DO_NOT_RENDER_RAW_PROMPT";
    let (registry, tuple, _authority, _key, _grant_now) =
        admitted_registry(&root, secret_marker.as_bytes());
    let selected = canonical_selection(&registry, &tuple, 100);
    let output = compile_prompt_registry_v3(
        &registry,
        &selected.portfolio,
        &selected.exercise_request,
        request(&tuple, 16_384),
        &tokenizer(&tuple),
    )
    .expect("canonical V3 compilation");
    assert!(!format!("{output:?}").contains(secret_marker));
}

struct ReceiptVerifier;

impl ContextProviderDeliveryVerifierV2 for ReceiptVerifier {
    fn verifier_digest(&self) -> Digest32 {
        digest("v3-normal-delivery-verifier")
    }

    fn verify_delivery(
        &self,
        receipt: &ProviderInvocationReceipt,
        preparation: &ContextDeliveryPreparationV2,
    ) -> Result<codex_hepta_context_compiler::ContextProviderDeliveryDecisionV2, String> {
        let expected = codex_hepta_contracts::Sha256Digest::for_bytes(
            preparation.preparation_digest().as_array(),
        );
        if receipt
            .intent
            .binding
            .ephemeral_input_witness_sha256
            .as_ref()
            != Some(&expected)
        {
            return Err("witness does not match preparation".to_owned());
        }
        Ok(
            codex_hepta_context_compiler::ContextProviderDeliveryDecisionV2 {
                evidence_digest: digest("v3-normal-delivery-evidence"),
                recorded_at_unix_ms: 201,
            },
        )
    }
}

fn completed_receipt(
    compiled: &PromptRegistryCompiledContextV3,
    prepared: &PreparedPromptDeliveryV3,
) -> ProviderInvocationReceipt {
    use codex_hepta_contracts::PROVIDER_EVIDENCE_SCHEMA_VERSION;
    use codex_hepta_contracts::ProviderInvocationIntent;
    use codex_hepta_contracts::ProviderRequestBinding;
    use codex_hepta_contracts::ProviderRequestKind;
    use codex_hepta_contracts::ProviderTerminal;
    use codex_hepta_contracts::ProviderTransport;
    use codex_hepta_contracts::Sha256Digest;
    let binding = ProviderRequestBinding {
        schema_version: PROVIDER_EVIDENCE_SCHEMA_VERSION,
        thread_id: "thread-v3-positive".to_owned(),
        turn_id: "turn-v3-positive".to_owned(),
        host_request_binding_id_sha256: Sha256Digest::for_bytes(b"v3-host-request"),
        request_kind: ProviderRequestKind::Turn,
        provider_id: compiled.execution_profile.provider_id.clone(),
        provider_config_sha256: Sha256Digest::for_bytes(b"v3-provider-config"),
        model: compiled.execution_profile.provider_model.clone(),
        transport: ProviderTransport::Http,
        endpoint_sha256: Sha256Digest::for_bytes(b"/responses"),
        logical_request_sha256: Sha256Digest::for_bytes(b"v3-logical-request"),
        wire_semantic_sha256: Sha256Digest::for_bytes(b"v3-wire-semantics"),
        ephemeral_input_sha256: Some(Sha256Digest::for_bytes(compiled.payload())),
        ephemeral_input_witness_sha256: Some(Sha256Digest::for_bytes(
            prepared.preparation.preparation_digest().as_array(),
        )),
        previous_response_id_sha256: None,
        generate: true,
    };
    ProviderInvocationReceipt::new(
        ProviderInvocationIntent::for_host_attempt_id("v3-host-attempt", binding),
        ProviderTerminal::Completed {
            response_id_sha256: Sha256Digest::for_bytes(b"v3-response"),
            response_items_sha256: Sha256Digest::for_bytes(b"v3-items"),
            token_usage_sha256: Sha256Digest::for_bytes(b"v3-usage"),
            end_turn: Some(true),
        },
    )
}

#[test]
fn registry_snapshot_domains_support_normal_preparation_and_delivery() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let (registry, tuple, _, _, _) = admitted_registry(
        &temporary.path().join("registry-normal-delivery"),
        b"Check the current context before dispatch.",
    );
    let selected = canonical_selection(&registry, &tuple, 100);
    let compiled = compile_prompt_registry_v3(
        &registry,
        &selected.portfolio,
        &selected.exercise_request,
        request(&tuple, 16_384),
        &tokenizer(&tuple),
    )
    .expect("compile");
    assert_eq!(
        compiled.execution_profile_digest(),
        profile(&tuple).digest()
    );
    assert_ne!(
        compiled.execution_profile_digest(),
        compiled.source_binding_digest()
    );
    let prepared =
        prepare_prompt_delivery_v3(&registry, &compiled, 200, id("preparation:v3:normal"))
            .expect("prepare from current registry");
    prepared
        .validate_for(&compiled)
        .expect("validate domain relationship");
    assert_ne!(
        prepared.verified_snapshot.snapshot_digest(),
        prepared.authority_successor.current().snapshot_digest(),
    );
    let provider_receipt = completed_receipt(&compiled, &prepared);
    let receipt = observe_prompt_delivery_v3(
        &compiled,
        &prepared,
        id("delivery:v3:normal"),
        &provider_receipt,
        &ReceiptVerifier,
        202,
    )
    .expect("observe completed request");
    assert_eq!(
        receipt.disposition(),
        codex_hepta_context_compiler::ContextDeliveryDispositionV2::Delivered,
    );
    assert_eq!(
        receipt.admission_snapshot_digest(),
        prepared.verified_snapshot.snapshot_digest(),
    );
}

#[test]
fn concrete_profile_revision_drift_fails_before_compilation() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let (registry, tuple, _authority, _key, _grant_now) = admitted_registry(
        &temporary.path().join("registry-profile-drift"),
        b"Check the concrete tokenizer revision.",
    );
    let selected = canonical_selection(&registry, &tuple, 100);
    let mut drifted = request(&tuple, 16_384);
    drifted.execution_profile.tokenizer.vocabulary_digest = digest("other-vocabulary");
    let error = compile_prompt_registry_v3(
        &registry,
        &selected.portfolio,
        &selected.exercise_request,
        drifted,
        &tokenizer(&tuple),
    )
    .expect_err("profile drift must fail");
    assert!(matches!(error, PromptProductV3Error::ProfileMismatch));
}
