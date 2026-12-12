use std::fs;

use codex_hepta_contracts::AgentId;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use super::FleetRegistry;
use super::lifecycle_path;
use crate::AgentLifecycle;
use crate::AgentManifest;
use crate::ResourceBudget;
use crate::WorkspaceBinding;

fn fixture() -> (tempfile::TempDir, FleetRegistry, crate::AgentRecord) {
    let temp = tempfile::tempdir().expect("temporary root");
    let root = temp.path().canonicalize().expect("canonical root");
    let fleet_root = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
    let registry = FleetRegistry::initialize(fleet_root.clone()).expect("registry");
    let workspace = root.join("workspace");
    fs::create_dir(&workspace).expect("workspace");
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("id");
    let manifest = AgentManifest::new(
        agent_id,
        WorkspaceBinding::new(&workspace, &fleet_root).expect("binding"),
        ResourceBudget::local_default(),
    )
    .expect("manifest");
    let record = registry.register(manifest).expect("register");
    (temp, registry, record)
}

#[test]
fn local_read_ignores_corrupt_peers_but_global_audit_still_rejects_them() {
    let (_temp, registry, record) = fixture();
    // Each added peer is deliberately incomplete. A reader that accidentally
    // enumerates the fleet will fail, independently of filesystem timing.
    for number in 1..=128 {
        let peer = format!("019153a4-3088-7e03-a56a-{number:012x}");
        fs::create_dir(registry.layout().agents_root().join(peer)).expect("peer");
        assert_eq!(
            registry
                .load_agent(&record.manifest.agent_id)
                .expect("local read"),
            record
        );
    }
    assert!(registry.load().is_err());
}

#[test]
fn local_read_observes_a_new_generation_without_cached_authority() {
    let (_temp, registry, mut expected) = fixture();
    expected.lifecycle = registry
        .compare_and_transition(
            &expected.manifest.agent_id,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )
        .expect("new generation");
    assert_eq!(
        registry
            .load_agent(&expected.manifest.agent_id)
            .expect("fresh read"),
        expected
    );
}

#[test]
fn local_read_still_rejects_its_own_corrupt_lifecycle_and_missing_manifest() {
    let (_temp, registry, record) = fixture();
    let path = lifecycle_path(record.layout.run_root(), /*generation*/ 0);
    let original = fs::read(&path).expect("original lifecycle");
    fs::write(&path, b"not-json").expect("corrupt local lifecycle");
    assert!(registry.load_agent(&record.manifest.agent_id).is_err());
    fs::write(path, original).expect("restore fixture lifecycle");
    fs::remove_file(record.layout.agent_config()).expect("remove own manifest");
    assert!(registry.load_agent(&record.manifest.agent_id).is_err());
}

#[cfg(unix)]
#[test]
fn local_read_rejects_a_symlinked_control_file() {
    let (_temp, registry, record) = fixture();
    let path = record.layout.agent_config();
    let target = path.with_extension("saved");
    fs::rename(path, &target).expect("move fixture manifest");
    std::os::unix::fs::symlink(target, path).expect("fixture symlink");
    assert!(registry.load_agent(&record.manifest.agent_id).is_err());
}

#[test]
fn warmed_manifest_reads_observe_changed_bytes_with_the_same_length_and_mtime() {
    let (_temp, registry, record) = fixture();
    let path = record.layout.agent_config();
    let original = fs::read(path).expect("original manifest");
    let modified = fs::metadata(path)
        .expect("manifest metadata")
        .modified()
        .expect("manifest timestamp");
    let mut expected = record.clone();
    expected.manifest.resources.memory_limit_mib = 8_192;
    let updated = toml::to_string(&expected.manifest).expect("updated manifest");
    assert_eq!(updated.len(), original.len());
    fs::write(path, updated).expect("update same-length manifest");
    fs::OpenOptions::new()
        .write(true)
        .open(path)
        .expect("manifest for timestamp")
        .set_times(fs::FileTimes::new().set_modified(modified))
        .expect("restore original timestamp");
    assert_eq!(
        fs::metadata(path)
            .expect("updated metadata")
            .modified()
            .expect("updated timestamp"),
        modified
    );
    assert_eq!(
        registry
            .load_agent(&record.manifest.agent_id)
            .expect("fresh local manifest"),
        expected
    );
    assert_eq!(
        registry
            .load()
            .expect("fresh global manifest")
            .agent(&record.manifest.agent_id),
        Some(&expected)
    );

    expected.manifest.schema_version = 2;
    fs::write(
        path,
        toml::to_string(&expected.manifest).expect("invalid schema manifest"),
    )
    .expect("replace manifest schema");
    assert!(matches!(
        registry.load_agent(&record.manifest.agent_id),
        Err(crate::FleetRegistryError::Corrupt(_))
    ));
}

#[cfg(unix)]
#[test]
fn warmed_manifest_reads_revalidate_the_workspace_filesystem() {
    let (temp, registry, record) = fixture();
    let workspace = record.manifest.workspace.as_path();
    let moved = temp.path().join("moved-workspace");
    fs::rename(workspace, &moved).expect("move the original workspace");
    std::os::unix::fs::symlink(&moved, workspace).expect("redirect the unchanged workspace path");
    assert!(registry.load_agent(&record.manifest.agent_id).is_err());
    assert!(registry.load().is_err());
}

#[cfg(unix)]
#[test]
fn warmed_manifest_reads_revalidate_private_directory_permissions() {
    use std::os::unix::fs::PermissionsExt;

    let (_temp, registry, record) = fixture();
    fs::set_permissions(
        record.layout.matrix_root(),
        fs::Permissions::from_mode(/*mode*/ 0o755),
    )
    .expect("change private directory permissions");
    assert!(matches!(
        registry.load_agent(&record.manifest.agent_id),
        Err(crate::FleetRegistryError::Corrupt(_))
    ));
    assert!(registry.load().is_err());
}

#[test]
fn warmed_global_reads_reject_a_new_workspace_overlap() {
    let (temp, registry, record) = fixture();
    let workspace = temp.path().join("peer-workspace");
    fs::create_dir(&workspace).expect("peer workspace");
    let workspace = workspace.canonicalize().expect("canonical peer workspace");
    let peer_id = AgentId::parse("019153a4-3088-7e03-a56a-9b1964f75dd3").expect("peer identity");
    let peer_manifest = AgentManifest::new(
        peer_id.clone(),
        WorkspaceBinding::new(&workspace, registry.layout().fleet_root()).expect("peer binding"),
        ResourceBudget::local_default(),
    )
    .expect("peer manifest");
    let mut peer = registry.register(peer_manifest).expect("register peer");
    registry.load().expect("warm both manifest entries");

    peer.manifest.workspace = record.manifest.workspace;
    fs::write(
        peer.layout.agent_config(),
        toml::to_string(&peer.manifest).expect("overlapping manifest"),
    )
    .expect("update peer workspace");
    assert_eq!(
        registry.load_agent(&peer_id).expect("owner-local read"),
        peer
    );
    assert!(matches!(
        registry.load(),
        Err(crate::FleetRegistryError::WorkspaceConflict { .. })
    ));
}
