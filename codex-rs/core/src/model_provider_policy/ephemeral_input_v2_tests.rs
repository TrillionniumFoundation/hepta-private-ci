use std::path::Path;

use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::EphemeralModelInputSource;
use codex_extension_api::ExtensionData;
use codex_extension_api::ModelProviderTransport;
use codex_protocol::models::ContentItem;
use codex_protocol::models::ResponseItem;
use pretty_assertions::assert_eq;

use super::*;

fn context<'a>(
    stores: (&'a ExtensionData, &'a ExtensionData, &'a ExtensionData),
    base_sha256: &'a ModelProviderSha256Digest,
) -> EphemeralModelInputContext<'a> {
    EphemeralModelInputContext {
        schema_version: EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION,
        session_store: stores.0,
        thread_store: stores.1,
        turn_store: stores.2,
        attempt_id: "model-provider-attempt:v1:test",
        base_logical_request_sha256: base_sha256,
        thread_id: "thread-1",
        turn_id: "turn-1",
        cwd: Path::new(TEST_ABSOLUTE_CWD),
        request_kind: ModelProviderRequestKind::Turn,
        provider_id: "provider-1",
        model: "model-1",
        transport: ModelProviderTransport::Http,
        generate: true,
        model_context_window: Some(128_000),
        max_content_bytes: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES,
        max_content_tokens: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS,
    }
}

#[test]
fn context_compiler_slot_preserves_exact_developer_bytes() {
    let stores = (
        ExtensionData::new("session"),
        ExtensionData::new("thread-1"),
        ExtensionData::new("turn-1"),
    );
    let base = bytes_sha256(b"base").expect("base digest");
    let context = context((&stores.0, &stores.1, &stores.2), &base);
    let content = "exact compiled developer policy";
    let proposal = EphemeralModelInputProposal::new_developer_policy(
        EphemeralModelInputSource::parse(HEPTA_CONTEXT_COMPILER_SOURCE).expect("source"),
        context.attempt_id,
        base.clone(),
        context.thread_id,
        context.turn_id,
        bytes_sha256(b"preparation").expect("preparation digest"),
        bytes_sha256(content.as_bytes()).expect("content digest"),
        content,
        7,
    )
    .expect("proposal")
    .with_final_use_guard(Box::new(FixtureFinalUseGuard));
    let prepared = prepare_ephemeral_model_input(&context, proposal).expect("prepared");
    let (item, binding, guard, observer) = prepared.into_parts();
    assert!(observer.is_none());
    assert!(guard.is_some());
    assert_eq!(
        binding.input_sha256(),
        &bytes_sha256(content.as_bytes()).expect("digest")
    );
    let ResponseItem::Message {
        role,
        content: items,
        ..
    } = item
    else {
        panic!("developer input must be a message");
    };
    assert_eq!(role, "developer");
    let [ContentItem::InputText { text }] = items.as_slice() else {
        panic!("developer input must have one text item");
    };
    assert_eq!(text, content);
}

#[test]
fn memory_source_cannot_claim_developer_policy_slot() {
    let stores = (
        ExtensionData::new("session"),
        ExtensionData::new("thread-1"),
        ExtensionData::new("turn-1"),
    );
    let base = bytes_sha256(b"base").expect("base digest");
    let context = context((&stores.0, &stores.1, &stores.2), &base);
    let proposal = EphemeralModelInputProposal::new_developer_policy(
        EphemeralModelInputSource::parse(HEPTA_MEMORY_SAME_THREAD_SOURCE).expect("source"),
        context.attempt_id,
        base.clone(),
        context.thread_id,
        context.turn_id,
        bytes_sha256(b"binding").expect("binding"),
        bytes_sha256(b"content").expect("content"),
        "content",
        1,
    )
    .expect("proposal shape");
    let error = prepare_ephemeral_model_input(&context, proposal)
        .err()
        .unwrap_or_else(|| panic!("role confusion must fail"));
    assert_eq!(
        error.reason_code(),
        "ephemeral_model_input_binding_mismatch"
    );
}

struct FixtureFinalUseGuard;

impl EphemeralModelInputFinalUseGuard for FixtureFinalUseGuard {
    fn revalidate(self: Box<Self>) -> codex_extension_api::ModelProviderPolicyFuture<'static, ()> {
        Box::pin(std::future::ready(Ok(())))
    }
}

fn developer_proposal(
    context: &EphemeralModelInputContext<'_>,
    content: &str,
    claimed_token_count: u32,
) -> EphemeralModelInputProposal {
    EphemeralModelInputProposal::new_developer_policy(
        EphemeralModelInputSource::parse(HEPTA_CONTEXT_COMPILER_SOURCE).expect("source"),
        context.attempt_id,
        context.base_logical_request_sha256.clone(),
        context.thread_id,
        context.turn_id,
        bytes_sha256(b"bounded preparation").expect("preparation digest"),
        bytes_sha256(content.as_bytes()).expect("content digest"),
        content,
        claimed_token_count,
    )
    .expect("bounded proposal")
    .with_final_use_guard(Box::new(FixtureFinalUseGuard))
}

#[test]
fn developer_slot_preserves_exact_utf8_at_the_host_rendered_boundary() {
    let stores = (
        ExtensionData::new("session"),
        ExtensionData::new("thread-1"),
        ExtensionData::new("turn-1"),
    );
    let base = bytes_sha256(b"base").expect("base digest");
    let mut context = context((&stores.0, &stores.1, &stores.2), &base);
    let content = "éé";
    context.max_content_bytes = content.len() as u32;
    context.max_content_tokens = content.len() as u32;
    context.model_context_window = Some(content.len() as i64);
    let proposal = developer_proposal(&context, content, /*claimed_token_count*/ 2);
    let prepared = prepare_ephemeral_model_input(&context, proposal).expect("bounded UTF-8");
    let (item, binding, guard, observer) = prepared.into_parts();
    assert!(observer.is_none());
    assert!(guard.is_some());
    assert_eq!(
        binding.input_sha256(),
        &bytes_sha256(content.as_bytes()).expect("exact rendered digest")
    );
    assert_eq!(
        item,
        ResponseItem::Message {
            id: None,
            role: "developer".to_owned(),
            content: vec![ContentItem::InputText {
                text: content.to_owned(),
            }],
            phase: None,
            internal_chat_message_metadata_passthrough: Some(
                codex_protocol::models::InternalChatMessageMetadataPassthrough {
                    content_item_kinds: Some(vec![codex_protocol::models::ContentItemKind(
                        "hepta.context_compiler_policy".to_owned(),
                    )]),
                    ..Default::default()
                },
            ),
        }
    );
}

#[test]
fn developer_slot_applies_each_lower_host_budget_to_rendered_text() {
    let stores = (
        ExtensionData::new("session"),
        ExtensionData::new("thread-1"),
        ExtensionData::new("turn-1"),
    );
    let base = bytes_sha256(b"base").expect("base digest");
    let content = "bounded!";
    for (max_bytes, max_tokens, window) in [(7, 8, 8), (8, 7, 8), (8, 8, 7)] {
        let mut context = context((&stores.0, &stores.1, &stores.2), &base);
        context.max_content_bytes = max_bytes;
        context.max_content_tokens = max_tokens;
        context.model_context_window = Some(window);
        // A bound tokenizer may charge less than bytes. The host still applies
        // its conservative rendered-byte charge to this new developer slot.
        let proposal = developer_proposal(&context, content, /*claimed_token_count*/ 1);
        let error = prepare_ephemeral_model_input(&context, proposal)
            .err()
            .expect("actual rendered text must fit every host bound");
        assert_eq!(error.reason_code(), "ephemeral_model_input_budget_exceeded");
    }
}

#[test]
fn developer_proposal_cannot_enlarge_the_absolute_host_ceiling() {
    let stores = (
        ExtensionData::new("session"),
        ExtensionData::new("thread-1"),
        ExtensionData::new("turn-1"),
    );
    let base = bytes_sha256(b"base").expect("base digest");
    let context = context((&stores.0, &stores.1, &stores.2), &base);
    let at_limit = "x".repeat(EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES as usize);
    let proposal = developer_proposal(
        &context,
        &at_limit,
        EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS,
    );
    prepare_ephemeral_model_input(&context, proposal).expect("exact absolute boundary");
    let beyond_limit = format!("{at_limit}x");
    assert!(
        EphemeralModelInputProposal::new_developer_policy(
            EphemeralModelInputSource::parse(HEPTA_CONTEXT_COMPILER_SOURCE).expect("source"),
            context.attempt_id,
            context.base_logical_request_sha256.clone(),
            context.thread_id,
            context.turn_id,
            bytes_sha256(b"bounded preparation").expect("preparation digest"),
            bytes_sha256(beyond_limit.as_bytes()).expect("content digest"),
            beyond_limit,
            /*claimed_token_count*/ 1,
        )
        .is_err()
    );
}
