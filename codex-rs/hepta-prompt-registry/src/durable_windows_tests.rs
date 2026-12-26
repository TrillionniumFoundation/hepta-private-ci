//! Actual private namespace and existing V3 recovery, without path adoption.
use crate::DurablePromptRegistry;
use crate::DurableRegistryError;
use crate::FactorSource;
use crate::Lifecycle;
use crate::PromptFactor;
use crate::TestMust;
use codex_hepta_contracts::windows_private_owner::ParentAnchor;
use codex_hepta_contracts::windows_private_owner::PrivateStoreDirectory;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::error::Error;
use std::fs;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

type Result<T = ()> = std::result::Result<T, Box<dyn Error>>;
static NEXT: AtomicU64 = AtomicU64::new(/*v*/ 0);
struct Fixture {
    parent: PathBuf,
    leaf: String,
}
impl Fixture {
    fn new() -> Result<(Self, PrivateStoreDirectory)> {
        let parent = PathBuf::from(format!(r"{}\", std::env::var("SystemDrive")?));
        let nonce = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let sequence = NEXT.fetch_add(/*val*/ 1, Ordering::Relaxed);
        let leaf = format!(
            "hepta-registry-owner-{}-{nonce}-{sequence}",
            std::process::id()
        );
        let directory = ParentAnchor::for_create_only(&parent)?.create_private_directory(&leaf)?;
        Ok((
            Self { parent, leaf },
            PrivateStoreDirectory::Fresh(directory),
        ))
    }
    fn cold(&self) -> Result<PrivateStoreDirectory> {
        Ok(PrivateStoreDirectory::Existing(
            ParentAnchor::for_create_only(&self.parent)?.open_existing_candidate(&self.leaf)?,
        ))
    }
    fn path(&self, leaf: &str) -> PathBuf {
        self.parent.join(&self.leaf).join(leaf)
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        for name in [
            "registry.json",
            "registry.next",
            "registry.payloads",
            "registry.lock",
        ] {
            let _ = fs::remove_file(self.path(name));
        }
        let _ = fs::remove_dir(self.parent.join(&self.leaf));
    }
}

#[test]
fn native_registry_retains_os_lock_and_recovers_only_unselected_payload_tail() -> Result {
    let (fixture, input) = Fixture::new()?;
    let owner = DurablePromptRegistry::open_windows_private(input, /*maximum_records*/ 64)?;
    let digest = owner.registry()?.snapshot_digest();
    assert!(matches!(
        DurablePromptRegistry::open_windows_private(fixture.cold()?, /*maximum_records*/ 64),
        Err(DurableRegistryError::StateLocked)
    ));
    let metadata = fs::read(fixture.path("registry.json"))?;
    let committed = fs::read(fixture.path("registry.payloads"))?;
    drop(owner);
    let mut orphan = OpenOptions::new()
        .append(true)
        .open(fixture.path("registry.payloads"))?;
    orphan.write_all(b"unselected-tail")?;
    orphan.sync_all()?;
    drop(orphan);
    assert!(fs::metadata(fixture.path("registry.payloads"))?.len() > committed.len() as u64);
    let reopened =
        DurablePromptRegistry::open_windows_private(fixture.cold()?, /*maximum_records*/ 64)?;
    assert_eq!(reopened.registry()?.snapshot_digest(), digest);
    assert_eq!(fs::read(fixture.path("registry.payloads"))?, committed);
    assert_eq!(fs::read(fixture.path("registry.json"))?, metadata);
    Ok(())
}

#[test]
fn native_registry_corrupt_manifest_never_trims_or_rewrites_existing_state() -> Result {
    let (fixture, input) = Fixture::new()?;
    drop(DurablePromptRegistry::open_windows_private(
        input, /*maximum_records*/ 64,
    )?);
    let payload = fs::read(fixture.path("registry.payloads"))?;
    let corrupt = b"{\"schema\":3,\"invalid\":true}";
    fs::write(fixture.path("registry.json"), corrupt)?;
    assert!(matches!(
        DurablePromptRegistry::open_windows_private(fixture.cold()?, /*maximum_records*/ 64),
        Err(DurableRegistryError::Corrupt)
    ));
    assert_eq!(fs::read(fixture.path("registry.json"))?, corrupt);
    assert_eq!(fs::read(fixture.path("registry.payloads"))?, payload);
    assert!(!fixture.path("registry.next").exists());
    Ok(())
}

#[test]
fn native_registry_existing_marker_with_missing_manifest_never_reinitializes() -> Result {
    let (fixture, input) = Fixture::new()?;
    drop(DurablePromptRegistry::open_windows_private(
        input, /*maximum_records*/ 64,
    )?);
    let payload = fs::read(fixture.path("registry.payloads"))?;
    fs::remove_file(fixture.path("registry.json"))?;
    assert!(matches!(
        DurablePromptRegistry::open_windows_private(fixture.cold()?, /*maximum_records*/ 64),
        Err(DurableRegistryError::Corrupt)
    ));
    assert!(!fixture.path("registry.json").exists());
    assert_eq!(fs::read(fixture.path("registry.payloads"))?, payload);
    Ok(())
}

fn factor(name: &str) -> PromptFactor {
    PromptFactor {
        factor_id: StableId::new(name).must("factor id"),
        proposer_id: StableId::new("proposer:windows").must("proposer id"),
        semantic_version: StableId::new("v1").must("version"),
        semantic_purpose: "Windows durable owner recovery".to_owned(),
        authority_class: "registered_prompt_factor".to_owned(),
        eligible_objective_dimensions: vec![StableId::new("dimension:truth").must("dimension")],
        content_digest: Digest32::of_bytes(name.as_bytes()),
        source: FactorSource::GovernedInternal,
        lifecycle: Lifecycle::Draft,
    }
}

#[test]
fn windows_owner_is_exclusive_and_reopens_the_exact_committed_registry() {
    let (fixture, input) = Fixture::new().must("private namespace");
    let mut owner =
        DurablePromptRegistry::open_windows_private(input, /*maximum_records*/ 64).must("open");
    assert!(matches!(
        DurablePromptRegistry::open_windows_private(
            fixture.cold().must("existing private namespace"),
            /*maximum_records*/ 64,
        ),
        Err(DurableRegistryError::StateLocked)
    ));
    let factor = factor("factor:persisted");
    owner.register_factor(factor.clone()).must("commit");
    let digest = owner.registry().must("registry").snapshot_digest();
    drop(owner);
    let reopened = DurablePromptRegistry::open_windows_private(
        fixture.cold().must("existing private namespace"),
        /*maximum_records*/ 64,
    )
    .must("reopen");
    let registry = reopened.registry().must("registry");
    assert_eq!(registry.snapshot_digest(), digest);
    assert_eq!(registry.factor(&factor.factor_id), Some(&factor));
}

#[test]
fn windows_post_rename_sync_failure_poisoning_requires_real_reopen() {
    let (fixture, input) = Fixture::new().must("private namespace");
    let mut owner =
        DurablePromptRegistry::open_windows_private(input, /*maximum_records*/ 64).must("open");
    let committed = factor("factor:indeterminate");
    owner.fail_directory_sync_after_rename_once();
    assert!(matches!(
        owner.register_factor(committed.clone()),
        Err(DurableRegistryError::IndeterminateDurability)
    ));
    assert!(owner.requires_reopen());
    assert!(matches!(
        owner.registry(),
        Err(DurableRegistryError::ReopenRequired)
    ));
    assert!(matches!(
        owner.register_factor(factor("factor:forbidden-while-poisoned")),
        Err(DurableRegistryError::ReopenRequired)
    ));
    drop(owner);
    let reopened = DurablePromptRegistry::open_windows_private(
        fixture.cold().must("existing private namespace"),
        /*maximum_records*/ 64,
    )
    .must("reconcile");
    assert_eq!(
        reopened
            .registry()
            .must("registry")
            .factor(&committed.factor_id),
        Some(&committed)
    );
}

#[test]
fn windows_precommit_failure_and_truncated_snapshot_remain_fail_closed() {
    let (fixture, input) = Fixture::new().must("private namespace");
    let root = fixture.parent.join(&fixture.leaf);
    let mut owner =
        DurablePromptRegistry::open_windows_private(input, /*maximum_records*/ 64).must("open");
    let predecessor = factor("factor:predecessor");
    owner
        .register_factor(predecessor)
        .must("commit predecessor");
    let digest = owner.registry().must("registry").snapshot_digest();
    let bytes = std::fs::read(root.join("registry.json")).must("snapshot");
    owner.fail_storage_full_before_rename_once();
    assert!(matches!(
        owner.register_factor(factor("factor:failed")),
        Err(DurableRegistryError::StorageFull)
    ));
    assert!(!owner.requires_reopen());
    assert_eq!(owner.registry().must("registry").snapshot_digest(), digest);
    drop(owner);
    assert_eq!(
        std::fs::read(root.join("registry.json")).must("unchanged"),
        bytes
    );
    let reopened = DurablePromptRegistry::open_windows_private(
        fixture.cold().must("existing private namespace"),
        /*maximum_records*/ 64,
    )
    .must("reopen predecessor");
    assert_eq!(
        reopened.registry().must("registry").snapshot_digest(),
        digest
    );
    drop(reopened);
    std::fs::write(root.join("registry.json"), &bytes[..bytes.len() / 2]).must("truncate");
    assert!(matches!(
        DurablePromptRegistry::open_windows_private(
            fixture.cold().must("existing private namespace"),
            /*maximum_records*/ 64,
        ),
        Err(DurableRegistryError::Corrupt)
    ));
}
