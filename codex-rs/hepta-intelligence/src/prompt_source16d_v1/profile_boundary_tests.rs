use super::delivery;
use codex_hepta_context_compiler::ContextCompilerV2Error;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

struct ActualByteTokenizer;

impl ExactTokenizerV2 for ActualByteTokenizer {
    fn tokenizer_digest(&self) -> Digest32 {
        Digest32::of_bytes(b"tokenizer")
    }

    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        u64::try_from(bytes.len()).map_err(|_| ContextCompilerV2Error::Arithmetic)
    }
}

fn id(value: &str) -> Result<StableId, String> {
    StableId::new(value).map_err(|error| format!("valid profile-boundary fixture ID: {error}"))
}

#[test]
fn registry_priced_source_output_does_not_relax_current_exact_tokenizer_checks()
-> Result<(), String> {
    let directory = tempfile::tempdir().expect("profile boundary directory");
    let payload = b"Original registry pricing is deliberately four tokens.";
    let (registry, tuple, _, _, _) =
        delivery::tests::admitted_registry(&directory.path().join("registry"), payload);
    let selected = delivery::tests::canonical_selection(&registry, &tuple, 100);
    let profile = ContextModelProfileV2 {
        model_digest: tuple.model_digest,
        provider_id_digest: Digest32::of_bytes(b"provider"),
        provider_model_digest: tuple.model_digest,
        tokenizer_digest: tuple.tokenizer_digest,
        serializer_digest: Digest32::of_bytes(b"serializer"),
        template_digest: tuple.template_digest,
        tool_schema_digest: tuple.tool_schema_digest,
        maximum_context_tokens: 4096,
    };
    let source = delivery::compile_prompt_registry_v2(
        &registry,
        &selected.portfolio,
        &selected.exercise_request,
        delivery::PromptRegistryCompilationRequestV2 {
            compilation_id: id("source:compilation")?,
            serialization_id: id("source:serialization")?,
            attachment_id: id("source:attachment")?,
            registry_model_tuple: tuple.clone(),
            context_model_profile: profile.clone(),
            now_unix_ms: 100,
            token_budget: 4096,
            truncation_policy_digest: Digest32::of_bytes(b"truncation"),
        },
    )
    .expect("Source registry-priced protocol retains its own original outcome");
    assert_eq!(source.serialization.serialized_token_count(), 4);
    assert!(!source.authority.grants_any());
    let current = crate::compile_prompt_registry_v2(
        &registry,
        &selected.portfolio,
        &selected.exercise_request,
        crate::PromptRegistryCompilationRequestV2 {
            compilation_id: id("current:compilation")?,
            serialization_id: id("current:serialization")?,
            attachment_id: id("current:attachment")?,
            registry_model_tuple: tuple,
            context_model_profile: profile,
            now_unix_ms: 100,
            token_budget: 4096,
            truncation_policy_digest: Digest32::of_bytes(b"truncation"),
        },
        &ActualByteTokenizer,
    );
    assert!(matches!(
        current,
        Err(crate::PromptRegistryCompilationErrorV2::Pipeline(
            crate::PromptPipelineErrorV1::TokenCostMismatch(_)
        ))
    ));
    Ok(())
}
