use std::fs;
use std::fs::FileTimes;
use std::fs::OpenOptions;

use codex_hepta_contracts::AgentId;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use super::MAX_ENTRIES;
use super::MAX_TEXT_BYTES;
use super::ManifestDecodeCache;
use crate::AgentLifecycle;
use crate::AgentManifest;
use crate::AgentRecord;
use crate::FleetRegistry;
use crate::FleetRegistryError;
use crate::ResourceBudget;
use crate::WorkspaceBinding;

struct WarmFleet {
    _temp: tempfile::TempDir,
    registry: FleetRegistry,
    first: AgentRecord,
    second: AgentRecord,
}

impl WarmFleet {
    fn new() -> Self {
        let temp = tempfile::tempdir().expect("temporary fleet");
        let root = temp.path().canonicalize().expect("physical temporary root");
        let fleet = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet.clone()).expect("registry");
        let register = |number: u32| {
            let path = root.join(format!("workspace-{number}"));
            fs::create_dir(&path).expect("workspace");
            let id = AgentId::parse(format!("019153a4-3088-7e03-a56a-{number:012x}"))
                .expect("agent identity");
            registry
                .register(
                    AgentManifest::new(
                        id,
                        WorkspaceBinding::new(path, &fleet).expect("workspace binding"),
                        ResourceBudget::local_default(),
                    )
                    .expect("manifest"),
                )
                .expect("registration")
        };
        let first = register(/*number*/ 1);
        let second = register(/*number*/ 2);
        assert_eq!(registry.load().expect("warm full read").agents.len(), 2);
        Self {
            _temp: temp,
            registry,
            first,
            second,
        }
    }
}

#[test]
fn warm_decode_observes_changed_bytes_with_identical_length_and_mtime() {
    let fleet = WarmFleet::new();
    let path = fleet.first.layout.agent_config();
    let before = fs::metadata(path).expect("original metadata");
    let text = fs::read_to_string(path).expect("original manifest");
    let changed = text.replace("memory_limit_mib = 4096", "memory_limit_mib = 8192");
    assert_ne!(changed, text);
    assert_eq!(changed.len(), text.len());
    fs::write(path, changed).expect("change current bytes");
    OpenOptions::new()
        .write(true)
        .open(path)
        .expect("manifest file")
        .set_times(FileTimes::new().set_modified(before.modified().expect("mtime")))
        .expect("restore original mtime");
    let after = fs::metadata(path).expect("changed metadata");
    assert_eq!(after.len(), before.len());
    assert_eq!(after.modified().unwrap(), before.modified().unwrap());
    let clone = fleet.registry.clone();
    let id = &fleet.first.manifest.agent_id;
    let mut expected = fleet.first.clone();
    expected.manifest.resources.memory_limit_mib = 8192;
    assert_eq!(clone.load_agent(id).unwrap(), expected);
    assert_eq!(clone.load().unwrap().agent(id).unwrap(), &expected);
}

#[test]
fn warm_decode_rejects_current_invalid_and_missing_manifests() {
    let fleet = WarmFleet::new();
    let path = fleet.first.layout.agent_config();
    let id = &fleet.first.manifest.agent_id;
    let original = fs::read_to_string(path).unwrap();
    let mut bad_schema = fleet.first.manifest.clone();
    bad_schema.schema_version = 0;
    let mut bad_budget = fleet.first.manifest.clone();
    bad_budget.resources.turn_queue_capacity = 0;
    let mut bad_id = fleet.first.manifest.clone();
    bad_id.agent_id = fleet.second.manifest.agent_id.clone();
    for manifest in [bad_schema, bad_budget, bad_id] {
        fs::write(path, toml::to_string(&manifest).unwrap()).unwrap();
        for _ in 0..2 {
            assert!(fleet.registry.load_agent(id).is_err());
            assert!(fleet.registry.load().is_err());
        }
    }
    fs::write(path, "invalid [ toml").unwrap();
    assert!(fleet.registry.load_agent(id).is_err());
    fs::write(path, original).unwrap();
    assert_eq!(fleet.registry.load_agent(id).unwrap(), fleet.first);
    fs::remove_file(path).unwrap();
    assert!(fleet.registry.load_agent(id).is_err());
}

#[test]
fn warm_decode_revalidates_workspace_filesystem_state() {
    let fleet = WarmFleet::new();
    let workspace = fleet.first.manifest.workspace.as_path();
    let saved = workspace.with_extension("saved");
    fs::rename(workspace, &saved).unwrap();
    assert!(fleet.registry.load().is_err());
    #[cfg(unix)]
    {
        std::os::unix::fs::symlink(&saved, workspace).unwrap();
        assert!(fleet.registry.load().is_err());
        fs::remove_file(workspace).unwrap();
    }
    fs::rename(saved, workspace).unwrap();
    assert_eq!(
        fleet
            .registry
            .load_agent(&fleet.first.manifest.agent_id)
            .unwrap(),
        fleet.first
    );
}

#[test]
fn warm_decode_preserves_fresh_lifecycle_and_corruption_checks() {
    let fleet = WarmFleet::new();
    let id = &fleet.first.manifest.agent_id;
    let next = fleet
        .registry
        .compare_and_transition(id, /*expected_generation*/ 0, AgentLifecycle::Starting)
        .unwrap();
    assert_eq!(next.generation, 1);
    assert_eq!(fleet.registry.load_agent(id).unwrap().lifecycle, next);
    let state = fleet
        .first
        .layout
        .run_root()
        .join("lifecycle-00000000000000000001.json");
    fs::write(state, "invalid current lifecycle").unwrap();
    assert!(fleet.registry.load_agent(id).is_err());
    assert!(fleet.registry.load().is_err());
}

#[test]
fn warm_decode_preserves_global_workspace_isolation() {
    let fleet = WarmFleet::new();
    let mut changed = fleet.second.manifest.clone();
    changed.workspace = fleet.first.manifest.workspace.clone();
    fs::write(
        fleet.second.layout.agent_config(),
        toml::to_string(&changed).unwrap(),
    )
    .unwrap();
    assert!(matches!(
        fleet.registry.load(),
        Err(FleetRegistryError::WorkspaceConflict { .. })
    ));
}

#[test]
fn decode_capacity_and_large_text_fallback_preserve_original_results() {
    let fleet = WarmFleet::new();
    let text = fs::read_to_string(fleet.first.layout.agent_config()).unwrap();
    let cache = ManifestDecodeCache::default();
    for index in 0..=MAX_ENTRIES {
        let current = format!("{text}\n# cache entry {index}\n");
        assert_eq!(cache.decode(current).unwrap(), fleet.first.manifest);
    }
    assert_eq!(cache.entries.lock().unwrap().len(), MAX_ENTRIES);
    let mut overallocated = String::with_capacity(MAX_TEXT_BYTES * 4);
    overallocated.push_str(&text);
    assert!(overallocated.capacity() > MAX_TEXT_BYTES);
    assert_eq!(cache.decode(overallocated).unwrap(), fleet.first.manifest);
    {
        let entries = cache.entries.lock().unwrap();
        let (key, _) = entries.get_key_value(text.as_str()).unwrap();
        assert_eq!(key.capacity(), key.len());
        assert!(key.capacity() <= MAX_TEXT_BYTES);
    }
    let large = format!("{text}\n# {}\n", "x".repeat(MAX_TEXT_BYTES));
    assert_eq!(cache.decode(large.clone()).unwrap(), fleet.first.manifest);
    assert!(!cache.entries.lock().unwrap().contains_key(&large));
    fs::write(fleet.first.layout.agent_config(), large).unwrap();
    assert_eq!(
        fleet
            .registry
            .load_agent(&fleet.first.manifest.agent_id)
            .unwrap(),
        fleet.first
    );
}

#[test]
fn contended_manifest_caches_decode_current_bytes_without_waiting() {
    let fleet = WarmFleet::new();
    let id = &fleet.first.manifest.agent_id;
    let original = fs::read_to_string(fleet.first.layout.agent_config()).unwrap();
    let cache = super::ManifestParseCache::default();
    assert_eq!(
        cache.parse(id, original.clone()).unwrap(),
        fleet.first.manifest
    );
    let changed = original.replace("memory_limit_mib = 4096", "memory_limit_mib = 8192");
    assert_ne!(changed, original);
    let mut expected = fleet.first.manifest.clone();
    expected.resources.memory_limit_mib = 8192;

    let _agent_cache = cache.entries.lock().unwrap();
    let _text_cache = cache.decoder.entries.lock().unwrap();
    assert_eq!(cache.parse(id, changed).unwrap(), expected);
    assert!(cache.parse(id, "invalid [ toml".to_owned()).is_err());
}
