use std::sync::Arc;
use std::time::Duration;

use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::CognitiveRuntime;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::MemoryFederationHostProfile;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use super::runtime_fixture;
use crate::AgentdConfig;
use crate::AgentdError;
use crate::runtime::attach_federation_after_generation_fence;

#[tokio::test]
async fn configured_profile_reaches_generation_fenced_runtime_composition() {
    let fixture = runtime_fixture();
    let identity = &fixture.identity;
    let config = AgentdConfig::load(
        identity.fleet_root.clone(),
        identity.agent_id.clone(),
        identity.spawn_generation,
        identity.home_root.clone(),
        identity.run_root.clone(),
        identity.home_root.clone(),
        identity.workspace.clone(),
    )
    .expect("owned config");
    let profile = MemoryFederationHostProfile::try_new(
        Duration::from_secs(1),
        /*max_owner_candidates*/ 1,
        /*max_admitted_peers*/ 1,
        /*discovery_concurrency*/ 1,
        /*attempt_concurrency*/ 1,
        /*revalidation_concurrency*/ 1,
    )
    .expect("narrow profile")
    .with_per_owner_budget(Duration::from_millis(25))
    .expect("owner cap");
    let config = config.with_memory_federation_host_profile(profile);
    let root = HeptaFleetRoot::parse(identity.fleet_root.clone()).expect("fleet root");
    let mut owners = Vec::new();
    for suffix in ["13", "14"] {
        let owner = codex_hepta_contracts::AgentId::parse(format!(
            "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c{suffix}"
        ))
        .expect("owner id");
        let workspace = fixture._temp.path().join(format!("workspace-{suffix}"));
        std::fs::create_dir(&workspace).expect("owner workspace");
        let binding = WorkspaceBinding::new(workspace, &root).expect("owner binding");
        let manifest = AgentManifest::new(owner, binding, ResourceBudget::local_default())
            .expect("owner manifest");
        owners.push(
            fixture
                .registry
                .register(manifest)
                .expect("owner registration")
                .layout,
        );
    }
    let store = Arc::new(
        CognitiveStore::open(&identity.layout)
            .await
            .expect("cognitive owner"),
    );
    let runtime = attach_federation_after_generation_fence(
        &fixture.state,
        CognitiveRuntime::Available(Arc::clone(&store)),
        owners.clone(),
        config.memory_federation_host_profile(),
    )
    .await
    .expect("compose");
    assert_eq!(
        runtime,
        CognitiveRuntime::AvailableFederatedV2 {
            store,
            consumer_agent_id: identity.agent_id.clone(),
            owner_layouts: Arc::new(vec![owners[0].clone()]),
            omitted_owner_candidates: 1,
            host_profile: profile,
        }
    );
}

#[tokio::test]
async fn host_profile_selection_does_not_bypass_a_changed_generation() {
    let fixture = runtime_fixture();
    let store = Arc::new(
        CognitiveStore::open(&fixture.identity.layout)
            .await
            .expect("cognitive owner"),
    );
    fixture
        .registry
        .compare_and_transition(
            &fixture.identity.agent_id,
            /*expected_generation*/ 1,
            AgentLifecycle::Failed,
        )
        .expect("generation transition");
    let result = attach_federation_after_generation_fence(
        &fixture.state,
        CognitiveRuntime::Available(store),
        vec![fixture.identity.layout.clone()],
        MemoryFederationHostProfile::default(),
    )
    .await;
    assert!(matches!(result, Err(AgentdError::GenerationFenced(_))));
}
