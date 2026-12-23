//! Actual original owner files, signatures and OS locks under a synthetic fixture.
//! These regressions grant no production enrollment or external authority.

use super::super::tests::digest;
use super::super::tests::id;
use super::super::tests::lease;
use super::super::tests::manifest;
use super::super::tests::signed_head;
use super::super::tests::signer;
use super::super::tests::trust;
use super::super::tests::withdrawal_scope;
use super::*;

use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureError;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

fn publish_next(
    owner: &LearningArtifactOwnerHost,
    withdrawals: &DatasetWithdrawalRegistry,
    registry: &mut ArtifactRegistry,
    name: &str,
    generation: u64,
    now: u64,
) -> SignedCurrentArtifactHeadV1 {
    let predecessor = registry.snapshot().head_digest;
    let mut candidate = manifest();
    candidate.artifact_id = id(name);
    let admission = admit_manifest_at_withdrawal_head_v3(
        withdrawals,
        withdrawals.head_digest(),
        candidate,
        now,
    )
    .fixture("admit candidate");
    let mut transaction = owner
        .begin_publication(
            id(&format!("operation-{name}")),
            admission,
            withdrawals,
            registry,
            predecessor,
            now,
        )
        .fixture("begin publication");
    owner
        .stage_compatibility_registration(&transaction, registry, now)
        .fixture("register candidate");
    owner
        .ensure_payload_durable(&mut transaction, registry, b"payload", now)
        .fixture("durable payload");
    owner
        .ensure_registry_durable(
            &mut transaction,
            registry,
            withdrawals,
            digest("binding"),
            now,
        )
        .fixture("durable registry");
    let key = signer();
    let mut head = signed_head(
        &key,
        withdrawals.scope_digest().fixture("withdrawal scope"),
        registry.snapshot().head_digest,
    );
    head.witness.generation = Generation::new(generation).fixture("head generation");
    head.witness.predecessor_head_digest = predecessor;
    head.signature = key.sign(&head.signing_bytes()).to_bytes();
    owner
        .ensure_witness_durable(&mut transaction, &head, withdrawals, now)
        .fixture("durable current head");
    owner
        .acknowledge(&mut transaction, withdrawals, now)
        .fixture("acknowledge publication");
    head
}

fn store_files(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    let mut files = BTreeMap::new();
    for directory in [
        "writer",
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        for entry in fs::read_dir(root.join(directory)).fixture("list owner store") {
            let entry = entry.fixture("owner store entry");
            // Windows may deny a data read of the live owner's locked file.
            let bytes = if directory == "writer" {
                entry
                    .metadata()
                    .fixture("writer metadata")
                    .len()
                    .to_be_bytes()
                    .to_vec()
            } else {
                fs::read(entry.path()).fixture("read owner store file")
            };
            files.insert(entry.path(), bytes);
        }
    }
    for entry in fs::read_dir(root).fixture("root entries") {
        let entry = entry.fixture("root entry");
        if entry.file_type().fixture("root entry type").is_file() {
            files.insert(entry.path(), fs::read(entry.path()).fixture("root record"));
        }
    }
    files
}

struct OriginalReadFixture {
    directory: TempDir,
    owner: LearningArtifactOwnerHost,
    withdrawals: DatasetWithdrawalRegistry,
    registry: ArtifactRegistry,
    head: SignedCurrentArtifactHeadV1,
    now: u64,
}

impl OriginalReadFixture {
    fn new() -> Self {
        let directory = artifact_test_dir();
        let key = signer();
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
        let scope = withdrawals.scope_digest().fixture("scope");
        let now = 20;
        let owner = LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope),
            lease(&key, scope),
            now,
        )
        .fixture("original live owner");
        let mut registry = ArtifactRegistry::new();
        let observation = owner
            .acquire_current_observation_exclusive()
            .fixture("original writer observation");
        let head = publish_next(
            &owner,
            &withdrawals,
            &mut registry,
            "candidate",
            /*generation*/ 1,
            now,
        );
        observation
            .validate()
            .fixture("original publication observation");
        drop(observation);
        Self {
            directory,
            owner,
            withdrawals,
            registry,
            head,
            now,
        }
    }

    fn read_view(&self) -> LearningArtifactReadViewV1 {
        let root = self
            .directory
            .path()
            .canonicalize()
            .fixture("original canonical root");
        let uid = fs::symlink_metadata(&root)
            .fixture("original root owner")
            .uid();
        LearningArtifactReadViewV1::open_original(
            root,
            uid,
            trust(&signer(), self.withdrawals.scope_digest().fixture("scope")),
            self.head.clone(),
            self.now,
        )
        .fixture("original independent Root read view")
    }
}

#[test]
fn original_root_read_view_registry_uses_real_observation_and_keeps_failure_fenced() {
    let fixture = OriginalReadFixture::new();
    let reader = fixture.read_view();
    let before = store_files(fixture.directory.path());
    let blocking = fixture
        .owner
        .acquire_current_observation_exclusive()
        .fixture("independent real writer observation lock");
    assert!(matches!(
        reader
            .read_original_registry(fixture.now)
            .fixture_error("Root registry read cannot cross the real observation lock"),
        ArtifactOwnerHostError::CurrentObservationBusy
    ));
    blocking
        .validate()
        .fixture("the original lock is still retained");
    assert_eq!(store_files(fixture.directory.path()), before);
    drop(blocking);
    assert!(matches!(
        reader
            .read_original_registry(fixture.now)
            .fixture_error("restoring availability cannot revive a fenced handle"),
        ArtifactOwnerHostError::Indeterminate
    ));
    let fresh = fixture.read_view();
    let actual = fresh
        .read_original_registry(fixture.now)
        .fixture("new exact original read");
    assert_eq!(actual.registry().snapshot(), fixture.registry.snapshot());
    assert_eq!(store_files(fixture.directory.path()), before);
    assert!(matches!(
        LearningArtifactOwnerHost::open(
            fixture.directory.path(),
            trust(
                &signer(),
                fixture.withdrawals.scope_digest().fixture("scope")
            ),
            lease(
                &signer(),
                fixture.withdrawals.scope_digest().fixture("scope")
            ),
            fixture.now,
        )
        .fixture_error("a Root reader does not replace the lifetime writer"),
        ArtifactOwnerHostError::WriterFenceBusy
    ));
}

#[test]
fn original_root_read_view_withdrawals_uses_real_observation_and_keeps_failure_fenced() {
    let fixture = OriginalReadFixture::new();
    let binding = digest("binding");
    let initialization = fixture
        .owner
        .acquire_current_observation_exclusive()
        .fixture("original withdrawal writer observation");
    fixture
        .owner
        .persist_withdrawal_floor(&fixture.withdrawals, binding)
        .fixture("original durable withdrawal floor");
    fixture
        .owner
        .recover_original_withdrawal_frontier(&fixture.withdrawals, binding)
        .fixture("original physical withdrawal frontier");
    initialization
        .validate()
        .fixture("original withdrawal observation");
    drop(initialization);
    let reader = fixture
        .read_view()
        .with_original_withdrawal_floor(binding, fixture.withdrawals.clone())
        .fixture("independently retained withdrawal floor");
    assert_eq!(
        reader
            .read_original_withdrawals()
            .fixture("actual original withdrawals")
            .snapshot(),
        fixture.withdrawals.snapshot()
    );
    let before = store_files(fixture.directory.path());
    let blocking = fixture
        .owner
        .acquire_current_observation_exclusive()
        .fixture("independent actual withdrawal observation lock");
    assert!(matches!(
        reader
            .read_original_withdrawals()
            .fixture_error("Root withdrawal read cannot cross the real observation lock"),
        ArtifactOwnerHostError::CurrentObservationBusy
    ));
    blocking
        .validate()
        .fixture("the real observation remains held");
    drop(blocking);
    assert!(matches!(
        reader
            .read_original_withdrawals()
            .fixture_error("the failed withdrawal handle remains fenced"),
        ArtifactOwnerHostError::Indeterminate
    ));
    let fresh = fixture
        .read_view()
        .with_original_withdrawal_floor(binding, fixture.withdrawals.clone())
        .fixture("fresh handle to the exact same original frontier");
    assert_eq!(
        fresh
            .read_original_withdrawals()
            .fixture("restored original physical frontier")
            .snapshot(),
        fixture.withdrawals.snapshot()
    );
    assert_eq!(store_files(fixture.directory.path()), before);
}

#[test]
fn original_root_read_view_requires_complete_original_ack_phase_chain() {
    let fixture = OriginalReadFixture::new();
    let reader = fixture.read_view();
    let before = store_files(fixture.directory.path());
    let operation = id("operation-candidate");
    let first_phase = ordered_phases()
        .into_iter()
        .next()
        .fixture("original first phase");
    let checkpoint = fixture.owner.checkpoint_path(&operation, first_phase);
    let retained = fixture
        .directory
        .path()
        .join("retained-original-first-phase");
    fs::rename(&checkpoint, &retained).fixture("remove one actual phase while retaining ACK");
    assert!(matches!(
        reader
            .read_original_registry(fixture.now)
            .fixture_error("a readable ACK cannot cover a missing original phase"),
        ArtifactOwnerHostError::CheckpointGap
    ));
    fs::rename(&retained, &checkpoint).fixture("restore the exact original inode and bytes");
    assert!(matches!(
        reader
            .read_original_registry(fixture.now)
            .fixture_error("restored original records cannot revive a failed handle"),
        ArtifactOwnerHostError::Indeterminate
    ));
    let fresh = fixture.read_view();
    assert_eq!(
        fresh
            .read_original_registry(fixture.now)
            .fixture("complete original chain")
            .registry()
            .snapshot(),
        fixture.registry.snapshot()
    );
    assert_eq!(store_files(fixture.directory.path()), before);
}

#[test]
fn original_root_read_view_preserves_advanced_floor_and_sticky_rollback_rejection() {
    let mut fixture = OriginalReadFixture::new();
    let reader = fixture.read_view();
    let observation = fixture
        .owner
        .acquire_current_observation_exclusive()
        .fixture("actual original publication observation");
    let second = publish_next(
        &fixture.owner,
        &fixture.withdrawals,
        &mut fixture.registry,
        "candidate-next",
        /*generation*/ 2,
        fixture.now,
    );
    observation
        .validate()
        .fixture("second original publication observation");
    drop(observation);
    fixture.head = second.clone();
    assert_eq!(
        reader
            .read_original_registry(fixture.now)
            .fixture("actual acknowledged advance")
            .registry()
            .snapshot(),
        fixture.registry.snapshot()
    );
    let before = store_files(fixture.directory.path());
    let current_head = fixture.owner.signed_head_record_path(&second);
    let retained = fixture
        .directory
        .path()
        .join("retained-original-newer-head");
    fs::rename(&current_head, &retained).fixture("restore a physically older CURRENT inventory");
    assert!(matches!(
        reader
            .read_original_registry(fixture.now)
            .fixture_error("old physical records cannot satisfy the advanced original floor"),
        ArtifactOwnerHostError::CurrentHeadRollback
    ));
    fs::rename(&retained, &current_head).fixture("restore the exact newer head inode and bytes");
    assert!(matches!(
        reader
            .read_original_registry(fixture.now)
            .fixture_error("restored files cannot revive a rollback-fenced read view"),
        ArtifactOwnerHostError::Indeterminate
    ));
    let fresh = fixture.read_view();
    assert_eq!(
        fresh
            .read_original_registry(fixture.now)
            .fixture("fresh exact newer floor")
            .registry()
            .snapshot(),
        fixture.registry.snapshot()
    );
    assert_eq!(store_files(fixture.directory.path()), before);
}
