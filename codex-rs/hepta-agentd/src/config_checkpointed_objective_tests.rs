use std::path::PathBuf;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use super::AgentdConfig;

pub(crate) fn fixture() -> (tempfile::TempDir, AgentdConfig, PathBuf, PathBuf) {
    let temp = tempfile::tempdir().expect("temporary root");
    let root = temp.path().canonicalize().expect("canonical root");
    let fleet_path = root.join("fleet");
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet root");
    let registry = FleetRegistry::initialize(fleet_root.clone()).expect("registry");
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).expect("workspace");
    let id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent");
    let binding = WorkspaceBinding::new(workspace.clone(), &fleet_root).expect("binding");
    let manifest =
        AgentManifest::new(id.clone(), binding, ResourceBudget::local_default()).expect("manifest");
    let record = registry.register(manifest).expect("register");
    registry
        .compare_and_transition(&id, 0, AgentLifecycle::Starting)
        .expect("start");
    let home = record.layout.home_root().to_path_buf();
    let config = AgentdConfig::load(
        fleet_path,
        id,
        1,
        home.clone(),
        record.layout.run_root().to_path_buf(),
        home.clone(),
        workspace,
    )
    .expect("config");
    (
        temp,
        config,
        home.join("profile.json"),
        root.join("checkpoint.json"),
    )
}

#[test]
fn explicit_owner_pair_does_not_select_the_default_profile() {
    let (_temp, config, profile, checkpoint) = fixture();
    assert!(config.checkpointed_objective_owner().is_none());
    assert!(config.objective_profile_file().is_none());
    let config = config
        .with_checkpointed_objective_owner(profile.clone(), checkpoint.clone())
        .expect("explicit pair");
    let selected = config
        .checkpointed_objective_owner()
        .expect("selected owner");
    assert_eq!(selected.profile_file, profile);
    assert_eq!(selected.checkpoint_file, checkpoint);
    assert!(config.objective_profile_file().is_none());
    assert!(
        config
            .with_checkpointed_objective_owner(selected.profile_file, selected.checkpoint_file)
            .is_err(),
        "one process cannot replace its configured checkpointed owner"
    );
}

#[test]
fn default_owner_conflict_is_rejected_in_both_builder_orders() {
    let (_temp, config, profile, checkpoint) = fixture();
    assert!(
        config
            .with_objective_profile_file(profile.clone())
            .with_checkpointed_objective_owner(profile, checkpoint)
            .is_err()
    );
    let (_second_temp, config, profile, checkpoint) = fixture();
    let config = config
        .with_checkpointed_objective_owner(profile.clone(), checkpoint)
        .expect("explicit owner")
        .with_objective_profile_file(profile);
    assert!(
        config
            .require_checkpointed_objective_compatibility()
            .is_err(),
        "startup must reject a default owner attached after the explicit builder"
    );
}

#[test]
fn checkpoint_inside_agent_home_is_rejected_before_owner_creation() {
    let (_temp, config, profile, _checkpoint) = fixture();
    let home = config.identity().layout.home_root().to_path_buf();
    assert!(
        config
            .with_checkpointed_objective_owner(profile, home.join("checkpoint.json"))
            .is_err()
    );
    assert!(!home.join("checkpointed-objective-run-start-v1").exists());
}
