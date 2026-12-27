use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use super::AgentdConfig;
use super::CognitiveRetrievalMode;
use super::parse_cognitive_retrieval_mode;
use crate::AgentdError;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";

#[test]
fn config_binds_exact_registered_agent_roots_and_workspace() {
    let temp = tempfile::tempdir().expect("temporary root");
    let root = temp
        .path()
        .canonicalize()
        .expect("canonical temporary root");
    let fleet_path = root.join("fleet");
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone()).expect("valid fleet root");
    let registry = FleetRegistry::initialize(fleet_root.clone()).expect("initialize registry");
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).expect("create workspace");
    let agent_id = AgentId::parse(AGENT_ID).expect("valid agent id");
    let binding = WorkspaceBinding::new(workspace.clone(), &fleet_root).expect("bind workspace");
    let mut resources = ResourceBudget::local_default();
    resources.turn_queue_capacity = 37;
    let manifest =
        AgentManifest::new(agent_id.clone(), binding, resources.clone()).expect("valid manifest");
    let record = registry.register(manifest).expect("register agent");
    registry
        .compare_and_transition(
            &agent_id,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )
        .expect("start generation");

    let mut config = AgentdConfig::load(
        fleet_path.clone(),
        agent_id.clone(),
        /*spawn_generation*/ 1,
        record.layout.home_root().to_path_buf(),
        record.layout.run_root().to_path_buf(),
        record.layout.home_root().to_path_buf(),
        workspace.clone(),
    )
    .expect("exact roots must load");
    let profile = codex_hepta_memory::MemoryFederationHostProfile::default()
        .with_per_owner_budget(std::time::Duration::from_millis(31))
        .expect("validated owner budget");
    config = config.with_memory_federation_host_profile(profile);
    assert_eq!(config.memory_federation_host_profile(), profile);
    assert_eq!(config.identity().agent_id, agent_id);
    assert_eq!(config.identity().workspace, workspace);
    assert_eq!(config.identity().resources, resources);
    let runtime_options = crate::app_runtime::app_server_runtime_options(
        config.identity(),
        codex_hepta_memory::CognitiveRuntime::Absent,
    )
    .expect("manifest resources must become App Server runtime options");
    assert_eq!(
        Some(37),
        runtime_options
            .turn_queue_capacity
            .map(std::num::NonZeroUsize::get)
    );
    assert_eq!(
        config.identity().layout.cognitive_root(),
        record.layout.cognitive_root()
    );
    assert!(
        config.take_production_operations().is_none(),
        "default config must not manufacture production-operation authority"
    );

    let duplicate_writer_error = AgentdConfig::load(
        fleet_path.clone(),
        agent_id,
        /*spawn_generation*/ 1,
        record.layout.home_root().to_path_buf(),
        record.layout.run_root().to_path_buf(),
        record.layout.home_root().to_path_buf(),
        workspace.clone(),
    )
    .err()
    .expect("a second agentd writer for the same registered home must be rejected");
    assert!(matches!(
        duplicate_writer_error,
        AgentdError::Invalid(message) if message.contains("already has a live writer lock")
    ));
    drop(config);

    assert!(
        AgentdConfig::load(
            fleet_path.clone(),
            AgentId::parse(AGENT_ID).expect("valid agent id"),
            /*spawn_generation*/ 1,
            root.join("wrong-home"),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )
        .is_err(),
        "cross-root home must fail closed"
    );
    assert!(
        AgentdConfig::load(
            fleet_path,
            AgentId::parse(AGENT_ID).expect("valid agent id"),
            /*spawn_generation*/ 1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            root.join("other-workspace"),
        )
        .is_err(),
        "workspace mismatch must fail closed"
    );
}

#[test]
fn cognitive_retrieval_process_profile_is_explicit_and_fail_closed() {
    use std::ffi::OsString;

    assert_eq!(
        parse_cognitive_retrieval_mode(/*value*/ None).expect("default profile"),
        CognitiveRetrievalMode::Compatibility
    );
    assert_eq!(
        parse_cognitive_retrieval_mode(Some(OsString::from("compatibility")))
            .expect("compatibility profile"),
        CognitiveRetrievalMode::Compatibility
    );
    assert_eq!(
        parse_cognitive_retrieval_mode(Some(OsString::from("hnmf-required")))
            .expect("HNMF profile"),
        CognitiveRetrievalMode::HnmfRequired
    );
    assert_eq!(
        parse_cognitive_retrieval_mode(Some(OsString::from("shadow"))).expect("shadow profile"),
        CognitiveRetrievalMode::Shadow
    );
    assert_eq!(
        parse_cognitive_retrieval_mode(Some(OsString::from("canary"))).expect("canary profile"),
        CognitiveRetrievalMode::Canary
    );
    for name in ["required", "hnmf-required"] {
        assert_eq!(
            parse_cognitive_retrieval_mode(Some(OsString::from(name))).expect("required profile"),
            CognitiveRetrievalMode::HnmfRequired
        );
    }
    assert_eq!(
        CognitiveRetrievalMode::Shadow.application(/*request_id*/ 16),
        super::CognitiveRetrievalApplication::ObserveOnly
    );
    assert_eq!(
        CognitiveRetrievalMode::Canary.application(/*request_id*/ 15),
        super::CognitiveRetrievalApplication::ObserveOnly
    );
    assert_eq!(
        CognitiveRetrievalMode::Canary.application(/*request_id*/ 16),
        super::CognitiveRetrievalApplication::Apply
    );
    assert_eq!(
        CognitiveRetrievalMode::HnmfRequired.application(/*request_id*/ 1),
        super::CognitiveRetrievalApplication::Apply
    );
    assert!(matches!(
        parse_cognitive_retrieval_mode(Some(OsString::from("auto"))),
        Err(AgentdError::Invalid(message))
            if message.contains("compatibility, shadow, canary, required or hnmf-required")
    ));
}

#[test]
fn canary_routes_the_original_request_partition_deterministically() {
    let applied = (0..32)
        .filter(|request_id| {
            CognitiveRetrievalMode::Canary.application(*request_id)
                == super::CognitiveRetrievalApplication::Apply
        })
        .collect::<Vec<_>>();
    assert_eq!(applied, vec![0, 16]);
    for request_id in 0..32 {
        assert_eq!(
            CognitiveRetrievalMode::Compatibility.application(request_id),
            super::CognitiveRetrievalApplication::Compatibility,
        );
        assert_eq!(
            CognitiveRetrievalMode::Shadow.application(request_id),
            super::CognitiveRetrievalApplication::ObserveOnly,
        );
    }
}

#[test]
fn retrieval_mode_selection_distinguishes_environment_default_from_explicit_compatibility() {
    use super::parse_cognitive_retrieval_mode_selection;
    use std::ffi::OsString;

    assert_eq!(
        parse_cognitive_retrieval_mode_selection(/*value*/ None).expect("unset default"),
        None,
    );
    assert_eq!(
        parse_cognitive_retrieval_mode_selection(Some(OsString::new())).expect("empty default"),
        None,
    );
    for (name, mode) in [
        ("compatibility", CognitiveRetrievalMode::Compatibility),
        ("shadow", CognitiveRetrievalMode::Shadow),
        ("canary", CognitiveRetrievalMode::Canary),
        ("required", CognitiveRetrievalMode::HnmfRequired),
        ("hnmf-required", CognitiveRetrievalMode::HnmfRequired),
    ] {
        assert_eq!(
            parse_cognitive_retrieval_mode_selection(Some(OsString::from(name)))
                .expect("explicit environment selection"),
            Some(mode),
        );
    }
    assert!(matches!(
        parse_cognitive_retrieval_mode_selection(Some(OsString::from("auto"))),
        Err(AgentdError::Invalid(message))
            if message.contains("compatibility, shadow, canary, required or hnmf-required"),
    ));
}
