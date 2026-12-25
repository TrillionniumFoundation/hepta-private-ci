use super::ContextCompilerRuntimeHostV2;
use super::PromptRuntimeHost;
use super::PromptRuntimeMode;
use pretty_assertions::assert_eq;

#[test]
fn runtime_modes_are_mutually_exclusive() {
    let host = ContextCompilerRuntimeHostV2::new(
        "context.compiler.runtime.v2",
        |_request| Box::pin(std::future::ready(Ok(None))),
        |_request| Box::pin(std::future::ready(Ok(()))),
        |_record| Box::pin(std::future::ready(Ok(()))),
        |_record| Box::pin(std::future::ready(Ok(()))),
    )
    .unwrap_or_else(|error| panic!("host: {error}"));
    let wrapper = PromptRuntimeHost::new_context_compiler_v2(host);
    assert_eq!(wrapper.mode(), PromptRuntimeMode::ContextCompilerV2);
}

#[test]
fn legacy_constructor_registers_only_legacy_contributors() {
    let host = PromptRuntimeHost::new(
        "legacy-runtime",
        |_request| Box::pin(std::future::ready(Ok(None))),
        |_record| Box::pin(std::future::ready(Ok(()))),
        |_record| Box::pin(std::future::ready(Ok(()))),
    )
    .expect("existing legacy constructor");
    assert_eq!(host.mode(), PromptRuntimeMode::LegacyV1);
    assert!(host.exact_tokenizer_capability_id().is_none());
    let mut builder = codex_extension_api::ExtensionRegistryBuilder::<()>::new();
    super::install_prompt_runtime(&mut builder, host);
    let registry = builder.build();
    assert_eq!(registry.context_contributors().len(), 1);
    assert_eq!(registry.model_provider_policy_contributors().len(), 1);
    assert!(registry.ephemeral_model_input_contributors().is_empty());
}
