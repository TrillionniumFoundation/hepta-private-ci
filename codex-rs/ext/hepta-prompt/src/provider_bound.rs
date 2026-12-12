//! Opt-in checks before the existing prompt owner records dispatch.
use codex_extension_api::ExtensionData;
use codex_extension_api::ModelProviderExactTokenizationState;
use codex_extension_api::ModelProviderExactTokenizerHost;
use codex_extension_api::ModelProviderInvocationInput;
use codex_extension_api::ModelProviderPolicyDecision;

pub(super) fn install_turn_tokenizer(
    turn_store: &ExtensionData,
    tokenizer: &ModelProviderExactTokenizerHost,
) {
    turn_store.insert_if(
        tokenizer.clone(),
        |current: Option<&ModelProviderExactTokenizerHost>| {
            current.is_none_or(|current| current == tokenizer)
        },
    );
}

pub(super) fn check_tokenization(
    input: &ModelProviderInvocationInput<'_>,
    tokenizer: &ModelProviderExactTokenizerHost,
) -> Option<ModelProviderPolicyDecision> {
    let Some(installed) = input.turn_store.get::<ModelProviderExactTokenizerHost>() else {
        return Some(block(
            "prompt_runtime_exact_tokenizer_missing",
            "source-bound prompt delivery requires an exact tokenizer host",
        ));
    };
    if installed.as_ref() != tokenizer {
        return Some(block(
            "prompt_runtime_exact_tokenizer_conflict",
            "turn tokenizer capability differs from the prompt runtime capability",
        ));
    }
    let Some(state) = input
        .turn_store
        .get::<ModelProviderExactTokenizationState>()
    else {
        return Some(block(
            "prompt_runtime_exact_tokenization_missing",
            "the frozen provider request was not tokenized",
        ));
    };
    let Some(receipt) = state.get(input.attempt_id) else {
        return Some(block(
            "prompt_runtime_exact_tokenization_missing",
            "no exact tokenization receipt exists for this physical attempt",
        ));
    };
    if receipt.tokenizer_capability_id() != tokenizer.capability_id()
        || receipt.descriptor().provider_id() != input.provider_id
        || receipt.descriptor().model() != input.model
        || receipt.wire_semantic_sha256() != input.wire_semantic_sha256
        || receipt.final_request_sha256() != input.wire_semantic_sha256
        || receipt.token_count() == 0
        || receipt.final_request_bytes() == 0
    {
        return Some(block(
            "prompt_runtime_exact_tokenization_binding_mismatch",
            "exact tokenization receipt does not bind this provider request",
        ));
    }
    None
}

fn block(reason_code: &str, message: &str) -> ModelProviderPolicyDecision {
    ModelProviderPolicyDecision::Block {
        reason_code: reason_code.to_owned(),
        message: message.to_owned(),
    }
}
