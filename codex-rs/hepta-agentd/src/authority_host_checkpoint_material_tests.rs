//! Root-only component qualification using real SQLite, the original backend
//! and actual dedicated publisher pidfds. Controlled grants/clocks remain test
//! inputs: these cases do not qualify the deployed Root ceremony or native G2.

use super::*;
use crate::authority_host_checkpoint::PreparedMaterialRecovery;
use pretty_assertions::assert_eq;
use std::os::unix::fs::MetadataExt;
use std::path::PathBuf;

impl Fixture {
    fn material_profile(&self) -> Result<RootMaterialProfile, AuthorityTrustError> {
        Ok(RootMaterialProfile {
            layout: HeptaFleetRoot::parse(self._temp.path().join("fleet"))
                .map_err(|_| AuthorityTrustError::Invalid)?
                .layout()
                .agent(&self.previous.head.owner_agent_id),
            root: self._temp.path().join("physical-material"),
            deadline: Duration::from_secs(5),
        })
    }

    fn image(&self) -> anyhow::Result<PathBuf> {
        let mut files = Vec::new();
        for entry in std::fs::read_dir(self.material_profile()?.root)? {
            let path = entry?.path();
            let name = path
                .file_name()
                .ok_or_else(|| anyhow::anyhow!("material entry has no filename"))?;
            if name.to_string_lossy().starts_with("image-") {
                files.push(path);
            }
        }
        assert_eq!(files.len(), 1);
        files
            .pop()
            .ok_or_else(|| anyhow::anyhow!("original material image is missing"))
    }

    fn observe_recovery(&self) -> Result<PreparedMaterialRecovery, AuthorityTrustError> {
        PreparedMaterialRecovery::observe(
            self.directory.clone(),
            self.material_profile()?,
            self.registration.clone(),
            self.clock.clone(),
            self.writer_custody()?,
        )
    }

    fn retire_for_material_recovery(&mut self) -> anyhow::Result<()> {
        self.old.stop()?;
        self.registration.writer_binding.expires_at_unix_seconds = 20;
        self.clock.expire_on.store(1, Ordering::SeqCst);
        Ok(())
    }
}

#[tokio::test]
#[ignore = "explicit root-owned data-bind qualification"]
async fn physical_current_survives_live_source_loss_and_refuses_corrupt_retained_image() {
    let f = Fixture::with_material(FixtureMaterial::Physical)
        .await
        .unwrap();
    let current = f.backend.current_for_handoff().unwrap();
    let image = f.image().unwrap();
    let metadata = image.metadata().unwrap();
    let observed = f.backend.observe_physical_current().unwrap();
    assert_eq!(observed.current(), &f.previous);
    assert_eq!(
        observed.material_sha256(),
        &Sha256Digest::for_bytes(&std::fs::read(&image).unwrap())
    );
    assert_eq!(observed.material_bytes(), metadata.len());
    assert_eq!(
        (metadata.uid(), metadata.mode() & 0o7777, metadata.nlink()),
        (0, 0o600, 1)
    );
    let live = f
        .material_profile()
        .unwrap()
        .layout
        .cognitive_root()
        .join("cognitive_1.sqlite3");
    std::fs::rename(&live, live.with_extension("retained-suspect")).unwrap();
    assert_eq!(f.backend.current_for_handoff().unwrap(), current);
    std::fs::OpenOptions::new()
        .write(true)
        .open(&image)
        .unwrap()
        .set_len(512)
        .unwrap();
    assert_eq!(
        f.backend.current_for_handoff(),
        Err(AuthorityTrustError::Unavailable)
    );
    assert_eq!(f.backend.load().unwrap(), current);
    assert!(f.backend.closed.load(Ordering::Acquire));
    assert!(!live.exists());
}

#[tokio::test]
#[ignore = "explicit root-owned data-bind qualification"]
async fn physical_recovery_requires_actual_old_exit_and_old_lease_expiry_before_installation() {
    let mut f = Fixture::with_material(FixtureMaterial::Physical)
        .await
        .unwrap();
    f.registration.writer_binding.expires_at_unix_seconds = 20;
    assert_eq!(
        f.observe_recovery().err(),
        Some(AuthorityTrustError::Conflict)
    );
    f.old.stop().unwrap();
    assert_eq!(
        f.observe_recovery().err(),
        Some(AuthorityTrustError::Unavailable)
    );
    assert_eq!(f.backend.load().unwrap(), f.previous.head);
    f.clock.expire_on.store(1, Ordering::SeqCst);
    let bytes = std::fs::read(f.image().unwrap()).unwrap();
    let root = f
        .material_profile()
        .unwrap()
        .layout
        .cognitive_root()
        .to_path_buf();
    let original = root.join("cognitive_1.sqlite3");
    std::fs::rename(&original, original.with_extension("suspect")).unwrap();
    let (adopted, installed) = f
        .observe_recovery()
        .unwrap()
        .install()
        .unwrap()
        .adopt()
        .unwrap();
    assert_eq!(std::fs::read(installed.path()).unwrap(), bytes);
    let current = adopted.current_for_handoff().unwrap();
    assert_eq!(current.last_current, f.previous.head.last_current);
    assert_eq!(current.counter, f.previous.head.counter + 1);
    assert_eq!(current.peer_lifetime, f.new.retained.lifetime);
    installed
        .release_to_registered_owner(/*uid*/ 60001, /*gid*/ 60001)
        .unwrap();
    assert_eq!(root.metadata().unwrap().uid(), 60001);
    assert_eq!(f.image().unwrap().metadata().unwrap().uid(), 0);
    assert_eq!(adopted.current_for_handoff().unwrap(), current);
    assert!(!original.exists());
}

#[tokio::test]
#[ignore = "explicit root-owned data-bind qualification"]
async fn adopted_current_before_uid_release_cannot_be_adopted_again_or_reinitialized() {
    let mut f = Fixture::with_material(FixtureMaterial::Physical)
        .await
        .unwrap();
    f.retire_for_material_recovery().unwrap();
    let (adopted, installed) = f
        .observe_recovery()
        .unwrap()
        .install()
        .unwrap()
        .adopt()
        .unwrap();
    let current = adopted.current_for_handoff().unwrap();
    drop(installed); // Controlled boundary: Root has not released the data UID.
    let profile = f.material_profile().unwrap();
    assert_eq!(profile.layout.cognitive_root().metadata().unwrap().uid(), 0);
    // The actual protected head now names the still-live successor. Its real
    // pidfd retirement gate refuses before any generation/adoption validation.
    assert_eq!(
        f.observe_recovery().err(),
        Some(AuthorityTrustError::Conflict)
    );
    assert!(
        HostCognitiveCheckpoint::initialize_fresh(
            f.directory.clone(),
            f.registration.clone(),
            current.last_current.clone(),
            f.clock.clone(),
        )
        .is_err()
    );
    assert_eq!(adopted.current_for_handoff().unwrap(), current);
    let retained = adopted
        .reopen_material_installation(f.writer_custody().unwrap())
        .unwrap();
    retained
        .release_to_registered_owner(/*uid*/ 60001, /*gid*/ 60001)
        .unwrap();
    assert_eq!(adopted.current_for_handoff().unwrap(), current);
    assert_eq!(
        f.material_profile()
            .unwrap()
            .layout
            .cognitive_root()
            .metadata()
            .unwrap()
            .uid(),
        60001
    );
}

#[tokio::test]
#[ignore = "explicit root-owned data-bind qualification"]
async fn physical_material_never_promotes_actual_dirty_current_predecessor() {
    let mut f = Fixture::with_material(FixtureMaterial::Physical)
        .await
        .unwrap();
    f.mutate(CognitiveCheckpointCommand::BeginWrites, /*sequence*/ 1)
        .unwrap();
    let dirty = f.previous.head.clone();
    f.retire_for_material_recovery().unwrap();
    assert_eq!(
        f.observe_recovery().err(),
        Some(AuthorityTrustError::Invalid)
    );
    assert_eq!(f.backend.load().unwrap(), dirty);
    assert_eq!(
        std::fs::read_dir(f.material_profile().unwrap().root)
            .unwrap()
            .count(),
        2
    );
}

#[tokio::test]
#[ignore = "explicit root-owned data-bind qualification"]
async fn interrupted_install_resumes_same_original_current_cas_without_republication() {
    let mut f = Fixture::with_material(FixtureMaterial::Physical)
        .await
        .unwrap();
    f.retire_for_material_recovery().unwrap();
    let installed = f.observe_recovery().unwrap().install().unwrap();
    let root = f
        .material_profile()
        .unwrap()
        .layout
        .cognitive_root()
        .to_path_buf();
    let pointer = root.join(".cognitive-active-v1");
    let pointer_bytes = std::fs::read(&pointer).unwrap();
    let database = root.join(std::str::from_utf8(&pointer_bytes).unwrap().trim());
    let identity = |path: &std::path::Path| {
        let value = path.metadata().unwrap();
        (
            value.dev(),
            value.ino(),
            value.uid(),
            value.mode(),
            value.nlink(),
        )
    };
    let original_files = (identity(&database), identity(&pointer));
    assert_eq!(f.backend.load().unwrap(), f.previous.head);
    // This lost handle leaves the original predecessor Current unchanged.
    // The separate memory qualification kills an actual installer here.
    drop(installed);

    let retry = f.observe_recovery().unwrap().install().unwrap();
    assert_eq!(f.backend.load().unwrap(), f.previous.head);
    assert_eq!((identity(&database), identity(&pointer)), original_files);
    assert_eq!(std::fs::read(&pointer).unwrap(), pointer_bytes);
    let (adopted, installed) = retry.adopt().unwrap();
    assert_eq!(installed.path(), database);
    let mut expected = f.previous.head.clone();
    expected.publisher_epoch = f.registration.publisher_epoch;
    expected.counter += 1;
    expected.last_mutation_sequence = 0;
    expected.last_request = None;
    expected.writer_binding = f.registration.writer_binding.clone();
    expected.peer_lifetime = f.registration.peer_lifetime.clone();
    assert_eq!(adopted.current_for_handoff().unwrap(), expected);
    assert_eq!((identity(&database), identity(&pointer)), original_files);
    assert_eq!(
        f.observe_recovery().err(),
        Some(AuthorityTrustError::Conflict)
    );
    installed
        .release_to_registered_owner(/*uid*/ 60001, /*gid*/ 60001)
        .unwrap();
    assert_eq!(adopted.current_for_handoff().unwrap(), expected);
}

#[tokio::test]
#[ignore = "explicit root-owned data-bind qualification"]
async fn failed_material_record_sync_cannot_authorize_retried_current_adoption() {
    use crate::authority_host_checkpoint::material::durability::FailureGuard;
    use crate::authority_host_checkpoint::material::durability::SyncStage;

    let mut f = Fixture::with_material(FixtureMaterial::Physical)
        .await
        .unwrap();
    f.retire_for_material_recovery().unwrap();
    let mut expected = f.previous.head.clone();
    expected.publisher_epoch = f.registration.publisher_epoch;
    expected.counter += 1;
    expected.last_mutation_sequence = 0;
    expected.last_request = None;
    expected.writer_binding = f.registration.writer_binding.clone();
    expected.peer_lifetime = f.registration.peer_lifetime.clone();
    let path = f.material_profile().unwrap().root.join(format!(
        "current-{}.json",
        token_for(&expected).unwrap().head_sha256.as_str()
    ));
    let failure = FailureGuard::enter(&path, SyncStage::Directory).unwrap();

    assert_eq!(
        f.observe_recovery()
            .unwrap()
            .install()
            .unwrap()
            .adopt()
            .err(),
        Some(AuthorityTrustError::Unavailable)
    );
    assert_eq!(failure.attempts(), 1);
    let visible = std::fs::read(&path).unwrap();
    let record: serde_json::Value = serde_json::from_slice(&visible).unwrap();
    assert_eq!(
        record["candidate"]["head"],
        serde_json::to_value(&expected).unwrap()
    );
    assert_eq!(f.backend.load().unwrap(), f.previous.head);

    // The same actual retired predecessor and live successor resume their
    // physical installation. The pre-existing candidate must be confirmed
    // again before the original protected Current CAS may run.
    assert_eq!(
        f.observe_recovery()
            .unwrap()
            .install()
            .unwrap()
            .adopt()
            .err(),
        Some(AuthorityTrustError::Unavailable)
    );
    assert_eq!(failure.attempts(), 2);
    assert_eq!(std::fs::read(&path).unwrap(), visible);
    assert_eq!(f.backend.load().unwrap(), f.previous.head);

    drop(failure);
    let (adopted, installed) = f
        .observe_recovery()
        .unwrap()
        .install()
        .unwrap()
        .adopt()
        .unwrap();
    assert_eq!(adopted.current_for_handoff().unwrap(), expected);
    assert_eq!(std::fs::read(&path).unwrap(), visible);
    assert_eq!(
        installed.path().metadata().unwrap().uid(),
        0,
        "the same Root installation remains retained before UID release"
    );
}

#[tokio::test]
#[ignore = "explicit root-owned data-bind qualification"]
async fn current_material_read_requires_both_syncs_and_never_revives_failed_publisher() {
    use crate::authority_host_checkpoint::material::durability::FailureGuard;
    use crate::authority_host_checkpoint::material::durability::SyncStage;

    for stage in [SyncStage::Record, SyncStage::Directory] {
        let f = Fixture::with_material(FixtureMaterial::Physical)
            .await
            .unwrap();
        let path = f.material_profile().unwrap().root.join(format!(
            "current-{}.json",
            f.previous.token.head_sha256.as_str()
        ));
        let original = std::fs::read(&path).unwrap();
        let failure = FailureGuard::enter(&path, stage).unwrap();
        assert_eq!(
            f.backend.current_for_handoff(),
            Err(AuthorityTrustError::Unavailable)
        );
        assert_eq!(failure.attempts(), 1);
        assert!(f.backend.closed.load(Ordering::Acquire));
        assert_eq!(f.backend.load().unwrap(), f.previous.head);
        assert_eq!(std::fs::read(&path).unwrap(), original);
        drop(failure);

        assert_eq!(
            f.backend.current_for_handoff(),
            Err(AuthorityTrustError::Unavailable)
        );
        let registration = HostCognitiveCheckpointRegistration {
            owner_agent_id: f.previous.head.owner_agent_id.clone(),
            publisher_epoch: f.previous.head.publisher_epoch,
            writer_binding: f.previous.head.writer_binding.clone(),
            peer_lifetime: f.previous.head.peer_lifetime.clone(),
        };
        let reopened =
            HostCognitiveCheckpoint::open(Arc::clone(&f.directory), registration, f.clock.clone())
                .unwrap()
                .require_existing_material(f.material_profile().unwrap())
                .unwrap();
        assert_eq!(reopened.current_for_handoff().unwrap(), f.previous.head);
        assert_eq!(std::fs::read(path).unwrap(), original);
    }
}
