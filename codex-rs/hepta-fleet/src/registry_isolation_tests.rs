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
fn cloned_reader_decodes_a_same_length_replacement_and_rejects_invalid_text() {
    let (_temp, registry, mut expected) = fixture();
    let reader = registry.clone();
    let path = expected.layout.agent_config();
    let id = &expected.manifest.agent_id;
    assert_eq!(reader.load_agent(id).expect("prime"), expected);
    let original = fs::read_to_string(path).expect("initial bytes");
    let replacement = original.replace("4096", "8192");
    assert_ne!(replacement, original);
    assert_eq!(replacement.len(), original.len());
    fs::write(path, &replacement).expect("new budget");
    expected.manifest.resources.memory_limit_mib = 8192;
    assert_eq!(registry.load_agent(id).expect("current budget"), expected);
    fs::write(path, replacement.replace("8192", "????")).expect("invalid text");
    assert!(reader.load_agent(id).is_err());
    fs::write(path, &replacement).expect("restore");
    assert_eq!(reader.load_agent(id).expect("restored"), expected);
}

#[test]
fn identical_manifest_still_requires_a_live_workspace() {
    let (_temp, registry, expected) = fixture();
    let id = &expected.manifest.agent_id;
    assert_eq!(registry.load_agent(id).expect("warm read"), expected);
    let root = expected.manifest.workspace.as_path();
    fs::remove_dir(root).expect("remove workspace");
    assert!(registry.load_agent(id).is_err());
    fs::create_dir(root).expect("restore workspace");
    assert_eq!(registry.load_agent(id).expect("fresh validation"), expected);
}

#[test]
fn contended_decoder_does_not_block_fresh_reads() {
    let (_temp, registry, expected) = fixture();
    let reader = registry.clone();
    let slot = registry.decoded.lock().expect("test slot");
    let saved = slot.as_ref().expect("registration read");
    assert_eq!(saved.value, expected.manifest);
    let id = expected.manifest.agent_id.clone();
    let (send, receive) = std::sync::mpsc::channel();
    let worker = std::thread::spawn(move || send.send(reader.load_agent(&id)));
    let observed = receive.recv_timeout(std::time::Duration::from_secs(5));
    drop(slot);
    worker.join().expect("reader").expect("send");
    assert_eq!(
        observed.expect("read while contended").expect("local read"),
        expected
    );
}

#[test]
fn large_valid_manifest_is_read_without_retaining_its_source() {
    let (_temp, registry, expected) = fixture();
    let path = expected.layout.agent_config();
    let original = fs::read_to_string(path).expect("fixture");
    let padding = "x".repeat(super::MAX_CACHED_MANIFEST_BYTES);
    fs::write(path, format!("{original}\n# {padding}\n")).expect("larger source");
    assert_eq!(
        registry
            .load_agent(&expected.manifest.agent_id)
            .expect("read"),
        expected
    );
    let slot = registry.decoded.lock().expect("test slot");
    let saved = slot.as_ref().expect("initial entry");
    assert_eq!(saved.source.as_ref(), original.as_str());
}
