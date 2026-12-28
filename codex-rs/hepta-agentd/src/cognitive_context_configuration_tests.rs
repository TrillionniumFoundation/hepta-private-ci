use super::*;
use pretty_assertions::assert_eq;

use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;

use crate::AgentdConfig;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::CognitiveRetrievalMode;
use crate::state::AgentdState;

async fn check_configured_control(
    suffix: u16,
    selected_mode: Option<CognitiveRetrievalMode>,
    mode_before_context: bool,
    requests: &[(u64, bool)],
    with_provider: bool,
) {
    let temp = tempfile::tempdir().expect("temporary registered host");
    let root = temp.path().canonicalize().expect("canonical host root");
    let fleet_path = root.join("fleet");
    #[cfg(windows)]
    drop(
        codex_utils_path::create_private_state_directory(&fleet_path)
            .expect("private fleet directory"),
    );
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet root");
    let registry = FleetRegistry::initialize(fleet_root.clone()).expect("actual registry");
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).expect("workspace");
    let owner =
        AgentId::parse(format!("00000000-0000-4000-8000-{suffix:012}")).expect("registered owner");
    let manifest = AgentManifest::new(
        owner.clone(),
        WorkspaceBinding::new(&workspace, &fleet_root).expect("workspace binding"),
        ResourceBudget::local_default(),
    )
    .expect("actual manifest");
    let record = registry.register(manifest).expect("register exact owner");
    registry
        .compare_and_transition(
            &owner,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )
        .expect("starting generation");
    let mut config = AgentdConfig::load(
        fleet_path,
        owner.clone(),
        /*spawn_generation*/ 1,
        record.layout.home_root().to_path_buf(),
        record.layout.run_root().to_path_buf(),
        record.layout.home_root().to_path_buf(),
        workspace,
    )
    .expect("actual configured process owner");
    assert_eq!(
        config.cognitive_retrieval_mode(),
        CognitiveRetrievalMode::Compatibility,
        "a default configuration without a provider stays compatible",
    );
    let (store, owner, context, excluded_id) = fixture_for_layout(&record.layout, owner).await;
    let expected_id = context.engram_snapshot.nodes[0].support[0]
        .record_id
        .as_str()
        .to_string();
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let provider: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(SwitchingContext {
        owner: owner.clone(),
        generation: 1,
        first: context.clone(),
        later: context,
        switch_after_first: false,
        calls: Arc::clone(&calls),
    });
    if mode_before_context {
        if let Some(mode) = selected_mode {
            config = config.with_cognitive_retrieval_mode(mode);
        }
    }
    if with_provider {
        config = config
            .with_cognitive_retrieval_context(provider)
            .expect("authenticated current context");
    }
    if !mode_before_context {
        if let Some(mode) = selected_mode {
            config = config.with_cognitive_retrieval_mode(mode);
        }
    }
    // Installation authenticates the current owner once. An incompatible
    // request must not consult it again in either builder order.
    let install_calls = calls.load(std::sync::atomic::Ordering::SeqCst);
    assert_eq!(install_calls, usize::from(with_provider));
    let mode = config.cognitive_retrieval_mode();
    assert_eq!(
        mode,
        selected_mode.unwrap_or(CognitiveRetrievalMode::HnmfRequired),
        "an explicit selection wins in either builder order",
    );
    let provider = config.cognitive_retrieval_context();
    assert_eq!(provider.is_some(), with_provider);
    let (identity, registry, writer_lock) = config.into_parts();
    let state = AgentdState::new(identity, registry.clone(), /*event_capacity*/ 16)
        .expect("actual state constructor");
    // These are the same config outputs installed by runtime::run. The read
    // below enters the actual state_control request arm, not a read wrapper
    // with a hard-coded Apply argument.
    state
        .cognitive_retrieval_mode
        .set(mode)
        .expect("install configured mode");
    if let Some(provider) = provider {
        assert!(state.cognitive_retrieval_context.set(provider).is_ok());
    }
    state
        .attach_cognitive_store(Arc::new(store.clone()))
        .expect("same registered SQLite owner");
    registry
        .compare_and_transition(
            &owner,
            /*expected_generation*/ 1,
            AgentLifecycle::Running,
        )
        .expect("running generation");
    state.refresh_generation().expect("actual generation fence");
    state
        .mark_runtime_prerequisites_ready()
        .expect("actual owner prerequisites");
    state
        .mark_app_server_ready()
        .expect("control fixture ready");

    for &(request_id, applies) in requests {
        let response = state
            .response(
                request_id,
                /*spawn_generation*/ 1,
                AgentdMethod::CognitiveContext {
                    query: "lemon".to_string(),
                    limit: 4,
                },
            )
            .await
            .expect("actual cognitive control response");
        if mode == CognitiveRetrievalMode::Compatibility && with_provider {
            // Startup rejects this configuration. Even direct state
            // construction must refuse it before consulting the provider.
            assert!(matches!(
                response.payload,
                AgentdPayload::Error { code, .. } if code == "cognitive_retrieval_context_unavailable"
            ));
            assert_eq!(
                calls.load(std::sync::atomic::Ordering::SeqCst),
                install_calls
            );
            continue;
        }
        let AgentdPayload::CognitiveContext(snapshot) = response.payload else {
            panic!("expected actual cognitive context");
        };
        if applies {
            assert_eq!(snapshot.items.len(), 1);
            assert_eq!(snapshot.items[0].memory_id, expected_id);
            assert!(
                snapshot
                    .items
                    .iter()
                    .all(|item| item.memory_id != excluded_id)
            );
        } else {
            assert_eq!(snapshot.items.len(), 2);
            assert!(
                snapshot
                    .items
                    .iter()
                    .any(|item| item.memory_id == expected_id)
            );
            assert!(
                snapshot
                    .items
                    .iter()
                    .any(|item| item.memory_id == excluded_id)
            );
        }
    }

    drop(state);
    store.close().await;
    drop(writer_lock);
    drop(temp);
}

#[tokio::test]
async fn implicit_current_context_applies_through_actual_control_request() {
    check_configured_control(
        /*suffix*/ 151,
        /*selected_mode*/ None,
        /*mode_before_context*/ false,
        &[(15, true)],
        /*with_provider*/ true,
    )
    .await;
}

#[tokio::test]
async fn explicit_compatibility_without_provider_retains_both_candidates() {
    check_configured_control(
        /*suffix*/ 156,
        Some(CognitiveRetrievalMode::Compatibility),
        /*mode_before_context*/ true,
        &[(15, false), (16, false)],
        /*with_provider*/ false,
    )
    .await;
}

#[tokio::test]
async fn explicit_compatibility_survives_both_provider_builder_orders() {
    for before in [true, false] {
        check_configured_control(
            /*suffix*/ 152,
            Some(CognitiveRetrievalMode::Compatibility),
            before,
            &[(15, false), (16, false)],
            /*with_provider*/ true,
        )
        .await;
    }
}

#[tokio::test]
async fn explicit_shadow_survives_both_provider_builder_orders() {
    for before in [true, false] {
        check_configured_control(
            /*suffix*/ 153,
            Some(CognitiveRetrievalMode::Shadow),
            before,
            &[(15, false), (16, false)],
            /*with_provider*/ true,
        )
        .await;
    }
}

#[tokio::test]
async fn explicit_canary_preserves_actual_request_partition_in_both_builder_orders() {
    for before in [true, false] {
        check_configured_control(
            /*suffix*/ 154,
            Some(CognitiveRetrievalMode::Canary),
            before,
            &[(15, false), (16, true)],
            /*with_provider*/ true,
        )
        .await;
    }
}

#[tokio::test]
async fn explicit_required_survives_both_provider_builder_orders() {
    for before in [true, false] {
        check_configured_control(
            /*suffix*/ 155,
            Some(CognitiveRetrievalMode::HnmfRequired),
            before,
            &[(15, true), (16, true)],
            /*with_provider*/ true,
        )
        .await;
    }
}
