//! Original finite model profiles retain the real store but remove generic tools.
use anyhow::Context as _;
use codex_features::Feature;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_paths::HeptaFleetRoot;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";

#[tokio::test]
async fn episodic_embedding_keeps_the_store_but_removes_implicit_memory_paths() -> anyhow::Result<()>
{
    isolated_embedding_keeps_only_the_original_store(
        super::AppServerModelToolProfile::ExplicitContextOnly,
    )
    .await
}

#[tokio::test]
async fn notes_seed_embedding_keeps_the_store_but_removes_implicit_memory_paths()
-> anyhow::Result<()> {
    isolated_embedding_keeps_only_the_original_store(
        super::AppServerModelToolProfile::NotesSeedOnly,
    )
    .await
}

async fn isolated_embedding_keeps_only_the_original_store(
    profile: super::AppServerModelToolProfile,
) -> anyhow::Result<()> {
    use codex_hepta_fleet::AgentManifest;
    use codex_hepta_fleet::FleetRegistry;
    use codex_hepta_fleet::WorkspaceBinding;
    use codex_hepta_memory::CognitiveRuntime;
    use codex_hepta_memory::CognitiveStore;
    use codex_hepta_memory_extension::HeptaMemoryFeatureFlags;
    use codex_hepta_memory_extension::HeptaMemoryThreadConfig;
    use std::sync::Arc;

    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let fleet = HeptaFleetRoot::parse(root.join("fleet"))?;
    let registry = FleetRegistry::initialize(fleet.clone())?;
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace)?;
    let record = registry.register(AgentManifest::new(
        AgentId::parse(AGENT_ID)?,
        WorkspaceBinding::new(workspace.clone(), &fleet)?,
        ResourceBudget::local_default(),
    )?)?;
    let identity = crate::AgentdIdentity {
        agent_id: record.manifest.agent_id,
        home_root: record.layout.home_root().into(),
        run_root: record.layout.run_root().into(),
        control_socket: record.layout.agentd_control_socket().into(),
        app_server_socket: record.layout.app_server_socket().into(),
        layout: record.layout,
        spawn_generation: 1,
        fleet_root: fleet.as_path().into(),
        workspace,
        resources: record.manifest.resources,
    };
    let store = Arc::new(CognitiveStore::open(&identity.layout).await?);
    let options = super::app_server_runtime_options_with_writer(
        &identity,
        CognitiveRuntime::Available(store.clone()),
        /*production_cognitive_mutation*/ None,
        /*qualification_turn_writer*/ None,
        /*prompt_runtime_host*/ None,
        /*graceful_drain*/ None,
        profile,
    )?;
    assert!(Arc::ptr_eq(
        options
            .hepta_cognitive_runtime
            .available_store()
            .context("retained store")?,
        &store
    ));

    assert_eq!(
        options.required_feature_states,
        std::collections::BTreeMap::from([
            (Feature::HeptaCognitiveWrite, false),
            (Feature::HeptaMemory, false),
            (Feature::MemoryTool, false),
            (Feature::TokenBudget, false),
        ])
    );
    assert!(!options.hepta_qualification_turn_writer_enabled);
    assert!(options.hepta_qualification_turn_writer.is_none());
    assert!(options.hepta_local_development_policy.is_none());

    // Simulate a later config/request trying to reopen both features. The
    // actual embedding constraints must still prevent the original
    // extension from creating the state that contributes cognitive tools.
    let mut features = codex_features::Features::with_defaults();
    features
        .enable(Feature::HeptaGovernance)
        .enable(Feature::HeptaMemory)
        .enable(Feature::HeptaCognitiveWrite);
    let mut standard_features = features.clone();
    let standard =
        super::app_server_runtime_options(&identity, CognitiveRuntime::Available(store))?;
    for (feature, enabled) in standard.required_feature_states {
        standard_features.set_enabled(feature, enabled);
    }
    assert!(
        HeptaMemoryThreadConfig::for_features(HeptaMemoryFeatureFlags {
            governance_enabled: standard_features.enabled(Feature::HeptaGovernance),
            memory_enabled: standard_features.enabled(Feature::HeptaMemory),
            read_only_enabled: true,
            write_enabled: standard_features.enabled(Feature::HeptaCognitiveWrite),
        })
        .is_some()
    );
    assert!(!standard_features.enabled(Feature::HeptaFiniteApplicationTools));
    for (feature, enabled) in options.required_feature_states {
        features.set_enabled(feature, enabled);
    }
    assert!(
        HeptaMemoryThreadConfig::for_features(HeptaMemoryFeatureFlags {
            governance_enabled: features.enabled(Feature::HeptaGovernance),
            memory_enabled: features.enabled(Feature::HeptaMemory),
            read_only_enabled: true,
            write_enabled: features.enabled(Feature::HeptaCognitiveWrite),
        })
        .is_none()
    );
    assert!(!features.enabled(Feature::HeptaFiniteApplicationTools));
    assert!(features.enabled(Feature::HeptaGovernance));
    assert!(!features.enabled(Feature::HeptaCognitiveWrite));
    Ok(())
}
