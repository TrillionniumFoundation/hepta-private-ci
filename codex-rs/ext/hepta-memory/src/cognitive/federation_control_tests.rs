use std::future::Future;
use std::task::Context;
use std::task::Waker;

use codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS;
use codex_extension_api::EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::ExtensionData;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ModelProviderTransport;
use codex_extension_api::TurnInputContributor;
use codex_extension_api::TurnInputEnvironment;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveRuntime;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederatedDiagnosticLedgerV2;
use codex_hepta_memory::FederationGrantRequest;
use codex_hepta_memory::FederationGrantScope;
use codex_hepta_memory::FederationProductControl;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_paths::HeptaFleetRoot;
use codex_protocol::user_input::UserInput;
use codex_utils_path_uri::PathUri;

use super::super::FederatedAttachmentCoverage;
use super::super::FederatedCognitiveExtension;
use super::super::federation_source_binding;
use super::super::now_unix_seconds;
use super::CancelFederationOnDrop;
use super::FederatedReadBinding;
use crate::extension::HeptaMemoryThreadState;
use crate::framing::workspace_digest;

#[test]
fn prepared_source_binding_commits_to_the_diagnostic_ledger() {
    let temp = tempfile::tempdir().expect("tempdir");
    let workspace = temp.path().canonicalize().expect("workspace");
    let query = Sha256Digest::for_bytes(b"same query");
    let content = Sha256Digest::for_bytes(b"same content");
    let ledger = FederatedDiagnosticLedgerV2::default();
    let changed = FederatedDiagnosticLedgerV2 {
        omitted_entries: 1,
        ..ledger.clone()
    };
    let coverage = FederatedAttachmentCoverage::default();
    let original = federation_source_binding(
        "thread",
        "turn",
        &workspace,
        &FederatedReadBinding {
            query_sha256: &query,
            diagnostics_sha256: &ledger.binding_sha256().unwrap(),
        },
        &coverage,
        &[],
        &content,
    );
    let altered = federation_source_binding(
        "thread",
        "turn",
        &workspace,
        &FederatedReadBinding {
            query_sha256: &query,
            diagnostics_sha256: &changed.binding_sha256().unwrap(),
        },
        &coverage,
        &[],
        &content,
    );
    assert!(original.is_some());
    assert!(altered.is_some());
    assert_ne!(original, altered);
}

#[tokio::test]
async fn dropping_pending_read_guard_cancels_its_owned_control() {
    let control = FederationProductControl::new();
    let mut pending = Box::pin(async {
        let _guard = CancelFederationOnDrop::new(control.clone());
        std::future::pending::<()>().await;
    });
    assert!(
        pending
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(pending);
    assert!(control.is_cancelled());

    let completed = FederationProductControl::new();
    let mut guard = CancelFederationOnDrop::new(completed.clone());
    guard.disarm();
    drop(guard);
    assert!(!completed.is_cancelled());
}

#[tokio::test]
async fn prepared_diagnostics_tamper_and_cancellation_fence_final_use() {
    let temp = tempfile::tempdir().expect("tempdir");
    let fleet_root = temp.path().join("fleet");
    std::fs::create_dir_all(&fleet_root).expect("fleet root");
    let fleet = HeptaFleetRoot::parse(fleet_root.canonicalize().expect("canonical fleet"))
        .expect("fleet")
        .layout();
    let owner_id = AgentId::parse("00000000-0000-4000-8000-000000000831").expect("owner id");
    let consumer_id = AgentId::parse("00000000-0000-4000-8000-000000000832").expect("consumer id");
    let owner_layout = fleet.agent(&owner_id);
    let owner = CognitiveStore::open(&owner_layout)
        .await
        .expect("owner store");
    let consumer = CognitiveStore::open(&fleet.agent(&consumer_id))
        .await
        .expect("consumer store");
    let owner_access = CognitiveAccess::agent_private(owner_id);
    let now = now_unix_seconds().expect("clock");
    let citation = owner
        .append_source(
            &owner_access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::ExplicitMemoryDirective,
                event_key: "diagnostics-final-use-source".to_string(),
                content: b"federated diagnostic cancellation custody".to_vec(),
                observed_at_unix_seconds: now,
            },
        )
        .await
        .expect("source");
    owner.remember_memory(&owner_access, &MemoryDraft {
        stable_key: "diagnostics-final-use-memory".to_string(),
        revision: MemoryRevisionDraft {
            scope: CognitiveScope::AgentPrivate,
            content: "federated diagnostic cancellation custody protects the violet lighthouse memory".to_string(),
            verification: MemoryVerification::Verified,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: now - 1,
            valid_to_unix_seconds: None,
            citations: vec![citation],
        },
    }).await.expect("memory");
    let workspace = temp.path().join("workspace");
    std::fs::create_dir_all(&workspace).expect("workspace");
    let workspace_uri =
        PathUri::from_host_native_path(workspace.canonicalize().unwrap()).expect("workspace URI");
    let workspace = workspace_uri.to_path_buf();
    owner
        .grant_federated_recall(
            &owner_access,
            &FederationGrantRequest {
                consumer_agent_id: consumer_id.clone(),
                scope: FederationGrantScope::new(
                    CognitiveScope::AgentPrivate,
                    workspace_digest(&workspace),
                ),
                effective_at_unix_seconds: now - 1,
                expires_at_unix_seconds: now + 3_600,
            },
        )
        .await
        .expect("grant");
    let runtime = CognitiveRuntime::from_open_result(Ok(consumer))
        .with_federation_sources(consumer_id, vec![owner_layout]);
    let extension = FederatedCognitiveExtension::from_runtime(runtime);
    let session_store = ExtensionData::new("session-diagnostics");
    let thread_store = ExtensionData::new("thread-diagnostics");
    thread_store.insert(HeptaMemoryThreadState::for_cognitive_test(
        /*attachment_proposal_enabled*/ true,
    ));
    let turn_store = ExtensionData::new("turn-diagnostics");
    let step_store = ExtensionData::new("step-diagnostics");
    let fragments = TurnInputContributor::contribute(
        &extension,
        codex_extension_api::TurnInputContext {
            turn_id: turn_store.level_id().to_string(),
            user_input: vec![UserInput::Text {
                text: "federated diagnostic cancellation custody".to_string(),
                text_elements: Vec::new(),
            }],
            environments: vec![TurnInputEnvironment {
                environment_id: "primary".to_string(),
                cwd: workspace_uri,
                is_primary: true,
            }],
        },
        /*extension_metrics*/ None,
        &session_store,
        &thread_store,
        &turn_store,
        &step_store,
    )
    .await;
    assert!(fragments.is_empty());
    let base = ModelProviderSha256Digest::parse("2".repeat(64)).expect("base digest");
    let input = |attempt_id| EphemeralModelInputContext {
        schema_version: EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION,
        session_store: &session_store,
        thread_store: &thread_store,
        turn_store: &turn_store,
        attempt_id,
        base_logical_request_sha256: &base,
        thread_id: thread_store.level_id(),
        turn_id: turn_store.level_id(),
        cwd: &workspace,
        request_kind: ModelProviderRequestKind::Turn,
        provider_id: "provider-diagnostics",
        model: "model-diagnostics",
        transport: ModelProviderTransport::Http,
        generate: true,
        model_context_window: Some(128_000),
        max_content_bytes: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES,
        max_content_tokens: EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS,
    };
    let original = turn_store
        .get::<FederatedDiagnosticLedgerV2>()
        .expect("diagnostic ledger");
    let mut altered = original.as_ref().clone();
    altered.omitted_entries += 1;
    turn_store.insert(altered);
    let rejected =
        EphemeralModelInputContributor::contribute(&extension, input("diagnostic-tamper"))
            .await
            .expect("contributor");
    assert!(rejected.is_none());
    turn_store.insert(original.as_ref().clone());
    let proposal =
        EphemeralModelInputContributor::contribute(&extension, input("diagnostic-restored"))
            .await
            .expect("contributor")
            .expect("unchanged diagnostic binding");
    let (content, guard) = proposal.into_content_and_final_use_guard();
    assert!(content.contains("violet lighthouse memory"));
    assert!(!content.contains("peer_digest"));
    let control = turn_store
        .get::<FederationProductControl>()
        .expect("owned control");
    control.cancel();
    let error = guard
        .expect("final-use guard")
        .revalidate()
        .await
        .expect_err("cancellation after assembly must fence dispatch");
    assert_eq!(error.reason_code(), "federated_memory_final_use_cancelled");
    let next = EphemeralModelInputContributor::contribute(&extension, input("after-cancellation"))
        .await
        .expect("contributor");
    assert!(next.is_none());
}
