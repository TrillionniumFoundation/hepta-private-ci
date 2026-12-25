use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputFinalUseGuard;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::EphemeralModelInputSource;
use codex_extension_api::ExtensionData;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderTransport;
use serde::Serialize;
use serde::Serializer;

use super::ProfiledEphemeralBinding;
use super::ProviderClientProfile;
use super::binding;
use super::ephemeral_input;
use super::ephemeral_input_source16d_v1;
use crate::config::Config;

struct SerializeCounter<'a>(&'a AtomicUsize);

impl Serialize for SerializeCounter<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        self.0.fetch_add(1, Ordering::SeqCst);
        serializer.serialize_str("must-not-be-serialized")
    }
}

#[test]
fn default_profile_keeps_current_binding() {
    assert_eq!(
        ProviderClientProfile::default(),
        ProviderClientProfile::Current
    );
    let registry = ExtensionRegistryBuilder::<Config>::new().build();
    let session = ExtensionData::new("session");
    let thread = ExtensionData::new("thread-1");
    let turn = ExtensionData::new("turn-1");
    let context = binding::ModelProviderPolicyContext {
        registry: &registry,
        session_store: &session,
        thread_store: &thread,
        turn_store: &turn,
        thread_id: "thread-1".to_owned(),
        turn_id: "turn-1".to_owned(),
        request_kind: ModelProviderRequestKind::Turn,
        ephemeral_input_cwd: None,
    };
    let logical = serde_json::json!({"model": "model-1", "input": ["base"]});
    let wire = serde_json::json!({"request": logical});
    let original = binding::prepare_model_provider_policy(
        &context,
        "provider-1",
        "model-1",
        ModelProviderTransport::Http,
        "https://example.test/v1/responses",
        &logical,
        &wire,
        None,
        true,
    )
    .expect("original current binding");
    let selected = ProviderClientProfile::default()
        .prepare_policy(
            &context,
            "provider-1",
            "model-1",
            ModelProviderTransport::Http,
            "https://example.test/v1/responses",
            &logical,
            &wire,
            None,
            true,
        )
        .expect("default binding");
    let original = original.invocation_input(&context);
    let selected = selected.invocation_input(&context);
    assert_eq!(selected.request_binding_id, original.request_binding_id);
    assert_eq!(
        selected.logical_request_sha256,
        original.logical_request_sha256
    );
    assert_eq!(selected.wire_semantic_sha256, original.wire_semantic_sha256);
    assert_eq!(selected.ephemeral_input_sha256, None);
    assert_ne!(selected.attempt_id, original.attempt_id);
}

#[test]
fn cross_profile_binding_is_rejected_before_serialization() {
    for profile in [
        ProviderClientProfile::Current,
        ProviderClientProfile::Source16dV1,
    ] {
        let registry = ExtensionRegistryBuilder::<Config>::new().build();
        let session = ExtensionData::new("session");
        let thread = ExtensionData::new("thread-1");
        let turn = ExtensionData::new("turn-1");
        let context = binding::ModelProviderPolicyContext {
            registry: &registry,
            session_store: &session,
            thread_store: &thread,
            turn_store: &turn,
            thread_id: "thread-1".to_owned(),
            turn_id: "turn-1".to_owned(),
            request_kind: ModelProviderRequestKind::Turn,
            ephemeral_input_cwd: None,
        };
        let logical = serde_json::json!({"input": ["base"]});
        let attempt = profile
            .prepare_attempt(
                &context,
                "provider-1",
                "model-1",
                ModelProviderTransport::Http,
                "https://example.test/v1/responses",
                &logical,
                None,
                true,
            )
            .expect("real attempt");
        let input = binding::bytes_sha256(b"bounded input").expect("input digest");
        let authority = binding::bytes_sha256(b"bounded authority").expect("authority digest");
        let opposite = match profile {
            ProviderClientProfile::Current => ProfiledEphemeralBinding::Source16dV1(
                ephemeral_input_source16d_v1::EphemeralModelInputBinding::new(input, authority),
            ),
            ProviderClientProfile::Source16dV1 => ProfiledEphemeralBinding::Current(
                ephemeral_input::EphemeralModelInputBinding::new(input, authority),
            ),
        };
        let serialized = AtomicUsize::new(0);
        let error = match attempt.finalize(
            &SerializeCounter(&serialized),
            &SerializeCounter(&serialized),
            Some(opposite),
        ) {
            Ok(_) => panic!("opposite profile must fail before finalization"),
            Err(error) => error,
        };
        assert_eq!(error.reason_code(), "model_provider_input_profile_mismatch");
        assert_eq!(serialized.load(Ordering::SeqCst), 0);
    }
}

#[test]
fn matching_profile_preserves_its_effective_input_binding() {
    for profile in [
        ProviderClientProfile::Current,
        ProviderClientProfile::Source16dV1,
    ] {
        let registry = ExtensionRegistryBuilder::<Config>::new().build();
        let session = ExtensionData::new("session");
        let thread = ExtensionData::new("thread-1");
        let turn = ExtensionData::new("turn-1");
        let context = binding::ModelProviderPolicyContext {
            registry: &registry,
            session_store: &session,
            thread_store: &thread,
            turn_store: &turn,
            thread_id: "thread-1".to_owned(),
            turn_id: "turn-1".to_owned(),
            request_kind: ModelProviderRequestKind::Turn,
            ephemeral_input_cwd: None,
        };
        let base = serde_json::json!({"input": ["base"]});
        let effective = serde_json::json!({"input": ["base", "attempt local reference"]});
        let wire = serde_json::json!({"request": effective});
        let attempt = profile
            .prepare_attempt(
                &context,
                "provider-1",
                "model-1",
                ModelProviderTransport::Http,
                "https://example.test/v1/responses",
                &base,
                None,
                true,
            )
            .expect("real attempt");
        let input = binding::bytes_sha256(b"bounded input").expect("input digest");
        let authority = binding::bytes_sha256(b"bounded authority").expect("authority digest");
        let same = match profile {
            ProviderClientProfile::Current => ProfiledEphemeralBinding::Current(
                ephemeral_input::EphemeralModelInputBinding::new(input.clone(), authority),
            ),
            ProviderClientProfile::Source16dV1 => ProfiledEphemeralBinding::Source16dV1(
                ephemeral_input_source16d_v1::EphemeralModelInputBinding::new(
                    input.clone(),
                    authority,
                ),
            ),
        };
        let prepared = attempt
            .finalize(&effective, &wire, Some(same))
            .expect("matching profile");
        let prepared = prepared.invocation_input(&context);
        assert_eq!(prepared.ephemeral_input_sha256.cloned(), Some(input));
        assert!(prepared.ephemeral_input_witness_sha256.is_some());
        assert_eq!(
            prepared.logical_request_sha256,
            &binding::canonical_sha256(&effective).expect("effective digest")
        );
    }
}

struct FinalUseGuard;
impl EphemeralModelInputFinalUseGuard for FinalUseGuard {
    fn revalidate(self: Box<Self>) -> codex_extension_api::ModelProviderPolicyFuture<'static, ()> {
        Box::pin(std::future::ready(Ok(())))
    }
}

#[test]
fn source_input_does_not_acquire_current_developer_slot() {
    let session = ExtensionData::new("session");
    let thread = ExtensionData::new("thread-1");
    let turn = ExtensionData::new("turn-1");
    let base = binding::bytes_sha256(b"base").expect("base digest");
    let context = EphemeralModelInputContext {
        schema_version: EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION,
        session_store: &session,
        thread_store: &thread,
        turn_store: &turn,
        attempt_id: "model-provider-attempt:v1:test",
        base_logical_request_sha256: &base,
        thread_id: "thread-1",
        turn_id: "turn-1",
        cwd: std::path::Path::new(if cfg!(windows) {
            r"C:\workspace"
        } else {
            "/workspace"
        }),
        request_kind: ModelProviderRequestKind::Turn,
        provider_id: "provider-1",
        model: "model-1",
        transport: ModelProviderTransport::Http,
        generate: true,
        model_context_window: Some(128_000),
        max_content_bytes: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES,
        max_content_tokens: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS,
    };
    let proposal = || {
        EphemeralModelInputProposal::new_developer_policy(
            EphemeralModelInputSource::parse("hepta_context_compiler_v2").expect("source"),
            context.attempt_id,
            base.clone(),
            context.thread_id,
            context.turn_id,
            binding::bytes_sha256(b"preparation").expect("preparation digest"),
            binding::bytes_sha256(b"bounded policy").expect("content digest"),
            "bounded policy",
            14,
        )
        .expect("proposal")
        .with_final_use_guard(Box::new(FinalUseGuard))
    };
    let current =
        ephemeral_input::prepare_ephemeral_model_input(&context, proposal()).expect("current slot");
    let (item, _, guard) = current.into_parts();
    assert!(guard.is_some());
    assert!(
        matches!(item, codex_protocol::models::ResponseItem::Message {role, ..} if role == "developer")
    );
    let error =
        match ephemeral_input_source16d_v1::prepare_ephemeral_model_input(&context, proposal()) {
            Ok(_) => panic!("source profile must not gain a current developer slot"),
            Err(error) => error,
        };
    assert_eq!(
        error.reason_code(),
        "ephemeral_model_input_binding_mismatch"
    );
}
