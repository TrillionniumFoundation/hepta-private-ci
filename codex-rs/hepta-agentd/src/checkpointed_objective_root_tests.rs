use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;

use codex_hepta_learning_ledger::checkpointed_run_start::RunStartStoreError;
use codex_hepta_types::Digest32;

use super::DIRECTORY;
use super::ObjectiveRunStartOwnedRoot;

fn test_identity(root: &Path) -> crate::AgentdIdentity {
    use std::os::unix::fs::PermissionsExt;

    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::AgentManifest;
    use codex_hepta_fleet::FleetRegistry;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_fleet::WorkspaceBinding;
    use codex_hepta_paths::HeptaFleetRoot;

    let fleet = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
    let registry = FleetRegistry::initialize(fleet.clone()).expect("registry");
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).expect("workspace");
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent id");
    let manifest = AgentManifest::new(
        agent.clone(),
        WorkspaceBinding::new(&workspace, &fleet).expect("workspace binding"),
        ResourceBudget::local_default(),
    )
    .expect("manifest");
    let registered = registry.register(manifest).expect("register");
    let identity = crate::AgentdIdentity {
        agent_id: agent,
        spawn_generation: 1,
        fleet_root: fleet.as_path().to_path_buf(),
        workspace,
        resources: registered.manifest.resources,
        home_root: registered.layout.home_root().to_path_buf(),
        run_root: registered.layout.run_root().to_path_buf(),
        control_socket: registered.layout.agentd_control_socket().to_path_buf(),
        app_server_socket: registered.layout.app_server_socket().to_path_buf(),
        layout: registered.layout,
    };
    std::fs::set_permissions(&identity.home_root, std::fs::Permissions::from_mode(0o700))
        .expect("private home");
    identity
}

fn profile() -> Digest32 {
    Digest32::of_bytes(b"checkpointed.profile")
}

#[test]
fn explicit_root_leaves_default_journal_untouched() {
    let temp = tempfile::tempdir().expect("tempdir");
    let base = temp.path().canonicalize().expect("canonical root");
    let identity = test_identity(&base);
    let default = identity.home_root.join("objective-run-start-v1");
    std::fs::create_dir(&default).expect("default directory");
    std::fs::write(default.join("journal.bin"), b"default history").expect("default bytes");
    let root = ObjectiveRunStartOwnedRoot::open(&identity, profile()).expect("explicit root");
    assert_eq!(root.path(), identity.home_root.join(DIRECTORY));
    assert_ne!(root.path(), default);
    assert_eq!(
        std::fs::read(default.join("journal.bin")).expect("default bytes"),
        b"default history"
    );
    assert!(root.check().is_ok());
}

#[test]
fn explicit_root_rejects_default_alias_and_legacy_migration() {
    let temp = tempfile::tempdir().expect("tempdir");
    let base = temp.path().canonicalize().expect("canonical root");
    let identity = test_identity(&base);
    let default = identity.home_root.join("objective-run-start-v1");
    std::fs::create_dir(&default).expect("default directory");
    std::fs::set_permissions(&default, std::fs::Permissions::from_mode(0o700)).expect("private");
    std::fs::write(default.join("journal.bin"), b"retained").expect("default bytes");
    let explicit = identity.home_root.join(DIRECTORY);
    std::os::unix::fs::symlink(&default, &explicit).expect("alias");
    assert!(ObjectiveRunStartOwnedRoot::open(&identity, profile()).is_err());
    std::fs::remove_file(&explicit).expect("remove alias");
    std::fs::create_dir(&explicit).expect("explicit directory");
    std::fs::set_permissions(&explicit, std::fs::Permissions::from_mode(0o700)).expect("private");
    std::fs::write(explicit.join("journal.bin"), b"legacy copy").expect("legacy");
    assert!(ObjectiveRunStartOwnedRoot::open(&identity, profile()).is_err());
    assert_eq!(
        std::fs::read(explicit.join("journal.bin")).expect("legacy remains"),
        b"legacy copy"
    );
    assert!(!explicit.join("active.bin").exists());
    assert_eq!(
        std::fs::read(default.join("journal.bin")).expect("default remains"),
        b"retained"
    );
}

#[test]
fn retained_root_replacement_and_permissions_fence_the_owner() {
    let temp = tempfile::tempdir().expect("tempdir");
    let base = temp.path().canonicalize().expect("canonical root");
    let identity = test_identity(&base);
    let root = ObjectiveRunStartOwnedRoot::open(&identity, profile()).expect("root");
    let moved = identity.home_root.join("retired-checkpointed-root");
    std::fs::rename(root.path(), &moved).expect("move root");
    std::fs::create_dir(root.path()).expect("replacement");
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700)).expect("private");
    assert_eq!(root.check(), Err(RunStartStoreError::NotRegular));
    std::fs::remove_dir(root.path()).expect("remove replacement");
    std::fs::rename(&moved, root.path()).expect("restore original");
    assert!(root.check().is_ok());
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o755)).expect("public");
    assert_eq!(root.check(), Err(RunStartStoreError::NotRegular));
}

#[test]
fn binding_is_separate_from_default_profile_and_root_domains() {
    let temp = tempfile::tempdir().expect("tempdir");
    let base = temp.path().canonicalize().expect("canonical root");
    let identity = test_identity(&base);
    let first = ObjectiveRunStartOwnedRoot::open(&identity, profile()).expect("root");
    let again = ObjectiveRunStartOwnedRoot::open(&identity, profile()).expect("reopen");
    let other = ObjectiveRunStartOwnedRoot::open(&identity, Digest32::of_bytes(b"other profile"))
        .expect("other profile binding");
    let mut old = b"hepta:agentd:objective-run-start-owner:v1\0".to_vec();
    old.extend_from_slice(identity.agent_id.as_str().as_bytes());
    old.extend_from_slice(profile().as_array());
    assert_eq!(first.binding(), again.binding());
    assert_ne!(first.binding(), other.binding());
    assert_ne!(first.binding(), Digest32::of_bytes(&old));
    assert!(ObjectiveRunStartOwnedRoot::open(&identity, Digest32::ZERO).is_err());
}
