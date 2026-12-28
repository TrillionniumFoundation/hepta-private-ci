//! Real owner files distinguish ACK readback from an exact writer continuation.

use super::super::tests::digest;
use super::super::tests::id;
use super::super::tests::lease;
use super::super::tests::manifest;
use super::super::tests::signed_head;
use super::super::tests::signer;
use super::super::tests::trust;
use super::super::tests::withdrawal_scope;
use super::*;
use crate::admit_manifest_at_withdrawal_head_v3;
#[cfg(any(target_os = "linux", target_os = "macos"))]
use crate::test_support::FixtureError;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;
use std::sync::atomic::Ordering;
use tempfile::TempDir;

struct AcknowledgedStore {
    owner: LearningArtifactOwnerHost,
    directory: TempDir,
    withdrawals: DatasetWithdrawalRegistry,
    registry: ArtifactRegistry,
    head: SignedCurrentArtifactHeadV1,
    witness_snapshot: ArtifactPublicationTransactionSnapshotV1,
    checkpoint: ArtifactOwnerPublicationCheckpointV1,
}

impl AcknowledgedStore {
    fn new(complete_provenance: bool) -> Self {
        let directory = artifact_test_dir();
        let key = signer();
        let scope = withdrawal_scope();
        let scope_digest = scope.digest();
        let owner = if complete_provenance {
            LearningArtifactOwnerHost::open_with_complete_provenance(
                directory.path(),
                trust(&key, scope_digest),
                lease(&key, scope_digest),
                /*required_current_head*/ None,
                /*now*/ 20,
            )
        } else {
            LearningArtifactOwnerHost::open(
                directory.path(),
                trust(&key, scope_digest),
                lease(&key, scope_digest),
                /*now*/ 20,
            )
        }
        .fixture("open retained owner");
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope);
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            manifest(),
            /*now*/ 20,
        )
        .fixture("admit actual publication");
        let mut registry = ArtifactRegistry::new();
        let predecessor = registry.snapshot().head_digest;
        let mut transaction = owner
            .begin_publication(
                id("ack-readback-operation"),
                admission,
                &withdrawals,
                &registry,
                predecessor,
                /*now*/ 20,
            )
            .fixture("persist prepared publication");
        owner
            .stage_compatibility_registration(&transaction, &mut registry, /*now*/ 20)
            .fixture("register candidate");
        owner
            .ensure_payload_durable(&mut transaction, &registry, b"payload", /*now*/ 20)
            .fixture("persist original payload");
        owner
            .ensure_registry_durable(
                &mut transaction,
                &registry,
                &withdrawals,
                digest("binding"),
                /*now*/ 20,
            )
            .fixture("persist original registry");
        let mut head = signed_head(&key, scope_digest, registry.snapshot().head_digest);
        head.witness.predecessor_head_digest = predecessor;
        head.signature = key.sign(&head.signing_bytes()).to_bytes();
        owner
            .ensure_witness_durable(&mut transaction, &head, &withdrawals, /*now*/ 20)
            .fixture("persist original witness and CURRENT");
        let witness_snapshot = transaction.snapshot();
        owner
            .acknowledge(&mut transaction, &withdrawals, /*now*/ 20)
            .fixture("write original ACK");
        let checkpoint = owner
            .recover_publication(&transaction.intent().operation_id)
            .fixture("recover actual phase chain")
            .fixture("original ACK exists")
            .checkpoint;
        Self {
            owner,
            directory,
            withdrawals,
            registry,
            head,
            witness_snapshot,
            checkpoint,
        }
    }

    fn ack_path(&self) -> PathBuf {
        self.owner
            .checkpoint_path(&self.checkpoint.operation_id, self.checkpoint.phase)
    }

    fn checkpoint_files(&self) -> BTreeMap<PathBuf, Vec<u8>> {
        fs::read_dir(self.owner.root.join("transactions"))
            .fixture("list original transactions")
            .map(|entry| {
                let path = entry.fixture("original transaction entry").path();
                let bytes = fs::read(&path).fixture("read actual transaction bytes");
                (path, bytes)
            })
            .collect()
    }
}

#[test]
fn ack_readback_never_recreates_a_missing_ack_but_exact_writer_resume_can_acknowledge() {
    for complete_provenance in [false, true] {
        let fixture = AcknowledgedStore::new(complete_provenance);
        fs::remove_file(fixture.ack_path()).fixture("remove the real ACK file");
        let before = fixture.checkpoint_files();
        assert!(matches!(
            fixture
                .owner
                .reconcile_acknowledged_publication(&fixture.checkpoint),
            Err(ArtifactOwnerHostError::CheckpointMismatch)
        ));
        assert!(!fixture.ack_path().try_exists().fixture("ACK stays absent"));
        assert_eq!(fixture.checkpoint_files(), before);
        let recovery = fixture
            .owner
            .recover_publication(&fixture.checkpoint.operation_id)
            .fixture("recover the real remaining chain")
            .fixture("witness checkpoint remains");
        assert_eq!(
            recovery.checkpoint.phase,
            ArtifactPublicationPhaseV1::WitnessDurable
        );
        assert!(recovery.requires_exact_snapshot);
        assert_eq!(
            fixture
                .owner
                .recovery_required_operations()
                .fixture("pending real writer continuation"),
            vec![recovery.checkpoint.clone()]
        );
        assert!(matches!(
            fixture
                .owner
                .reconcile_acknowledged_publication(&recovery.checkpoint),
            Err(ArtifactOwnerHostError::CheckpointMismatch)
        ));
        assert_eq!(fixture.checkpoint_files(), before);

        let mut resumed = fixture
            .owner
            .resume_publication(fixture.witness_snapshot.clone(), /*now*/ 20)
            .fixture("resume the actual saved witness continuation");
        fixture
            .owner
            .acknowledge(&mut resumed, &fixture.withdrawals, /*now*/ 20)
            .fixture("the retained writer explicitly acknowledges again");
        assert_eq!(
            fs::read(fixture.ack_path()).fixture("read actual replacement ACK"),
            encode_checkpoint(&fixture.checkpoint)
        );
    }
}

#[test]
fn ack_readback_and_startup_scan_require_every_original_phase() {
    for complete_provenance in [false, true] {
        for phase in ordered_phases()
            .into_iter()
            .filter(|phase| *phase != ArtifactPublicationPhaseV1::Acknowledged)
        {
            let fixture = AcknowledgedStore::new(complete_provenance);
            let path = fixture
                .owner
                .checkpoint_path(&fixture.checkpoint.operation_id, phase);
            let retained = fixture.directory.path().join("retained-original-phase");
            fs::rename(&path, &retained)
                .fixture("retain the exact original phase outside the chain");
            let before = fixture.checkpoint_files();
            assert!(matches!(
                fixture
                    .owner
                    .reconcile_acknowledged_publication(&fixture.checkpoint),
                Err(ArtifactOwnerHostError::CheckpointGap)
            ));
            assert!(matches!(
                fixture.owner.reconcile_readable_acknowledgements(),
                Err(ArtifactOwnerHostError::CheckpointGap)
            ));
            assert_eq!(fixture.checkpoint_files(), before);
            fs::rename(retained, path).fixture("restore the exact original inode and bytes");
            let restored = fixture.checkpoint_files();
            fixture
                .owner
                .reconcile_acknowledged_publication(&fixture.checkpoint)
                .fixture("complete original phase chain can be reconciled");
            assert_eq!(fixture.checkpoint_files(), restored);
        }
    }
}

#[test]
fn ack_readback_sync_failure_preserves_bytes_and_requires_actual_retry() {
    let fixture = AcknowledgedStore::new(/*complete_provenance*/ true);
    let before = fixture.checkpoint_files();
    fixture
        .owner
        .acknowledgement_sync_fault
        .store(/*val*/ true, Ordering::Relaxed);
    assert!(matches!(
        fixture
            .owner
            .reconcile_acknowledged_publication(&fixture.checkpoint),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
    assert_eq!(fixture.checkpoint_files(), before);
    fixture
        .owner
        .reconcile_acknowledged_publication(&fixture.checkpoint)
        .fixture("retry syncs the actual existing ACK");
    fixture
        .owner
        .reconcile_readable_acknowledgements()
        .fixture("startup readback syncs the same ACK");
    assert_eq!(fixture.checkpoint_files(), before);
    assert_eq!(
        fixture
            .owner
            .current_registry_view(/*now*/ 20)
            .fixture("original current registry")
            .registry()
            .snapshot(),
        fixture.registry.snapshot()
    );
    assert_eq!(
        fixture
            .owner
            .discover_current_head(/*now*/ 20)
            .fixture("original head discovery")
            .fixture("original CURRENT remains")
            .signed,
        fixture.head
    );
}

#[test]
fn ack_readback_rejects_noncanonical_existing_bytes_without_rewriting_them() {
    let fixture = AcknowledgedStore::new(/*complete_provenance*/ true);
    let encoded =
        String::from_utf8(encode_checkpoint(&fixture.checkpoint)).fixture("canonical ACK text");
    let acknowledged_at = fixture.checkpoint.acknowledged_at.fixture("real ACK time");
    let suffix = format!("{acknowledged_at}\n");
    let prefix = encoded
        .strip_suffix(&suffix)
        .fixture("ACK time is the final field");
    let noncanonical = format!("{prefix}0{acknowledged_at}\n").into_bytes();
    assert_eq!(
        decode_checkpoint(&noncanonical).fixture("same decoded facts"),
        fixture.checkpoint
    );
    fs::write(fixture.ack_path(), noncanonical).fixture("replace only the existing ACK bytes");
    let before = fixture.checkpoint_files();
    assert_eq!(
        fixture
            .owner
            .recover_publication(&fixture.checkpoint.operation_id)
            .fixture("recover same decoded facts")
            .fixture("ACK remains readable")
            .checkpoint,
        fixture.checkpoint
    );
    assert!(matches!(
        fixture
            .owner
            .reconcile_acknowledged_publication(&fixture.checkpoint),
        Err(ArtifactOwnerHostError::CheckpointMismatch)
    ));
    assert_eq!(fixture.checkpoint_files(), before);
}

#[test]
fn ack_readback_keeps_complete_provenance_required() {
    let fixture = AcknowledgedStore::new(/*complete_provenance*/ true);
    let admission = fixture
        .owner
        .root
        .join("admissions")
        .join(format!("{}.bin", fixture.checkpoint.admission_digest));
    fs::remove_file(admission).fixture("remove the actual complete admission");
    let before = fixture.checkpoint_files();
    assert!(
        fixture
            .owner
            .reconcile_acknowledged_publication(&fixture.checkpoint)
            .is_err()
    );
    assert_eq!(fixture.checkpoint_files(), before);
}

#[test]
fn ack_readback_rejects_changed_original_chain_binding() {
    let fixture = AcknowledgedStore::new(/*complete_provenance*/ false);
    let prepared_path = fixture.owner.checkpoint_path(
        &fixture.checkpoint.operation_id,
        ArtifactPublicationPhaseV1::Prepared,
    );
    let mut prepared =
        decode_checkpoint(&fs::read(&prepared_path).fixture("read the actual Prepared checkpoint"))
            .fixture("decode original Prepared checkpoint");
    prepared.intent_digest = digest("foreign-original-intent");
    fs::write(prepared_path, encode_checkpoint(&prepared))
        .fixture("replace an original binding while leaving ACK unchanged");
    let before = fixture.checkpoint_files();
    assert_eq!(
        fs::read(fixture.ack_path()).fixture("ACK bytes still match"),
        encode_checkpoint(&fixture.checkpoint)
    );
    assert!(matches!(
        fixture
            .owner
            .reconcile_acknowledged_publication(&fixture.checkpoint),
        Err(ArtifactOwnerHostError::CheckpointMismatch)
    ));
    assert_eq!(fixture.checkpoint_files(), before);
}

#[cfg(any(target_os = "linux", target_os = "macos"))]
#[test]
fn observed_reader_requires_the_complete_ack_chain_without_repair() {
    for complete_provenance in [false, true] {
        for phase in ordered_phases() {
            let fixture = AcknowledgedStore::new(complete_provenance);
            let reader = ArtifactOwnerCurrentReaderV1::open(
                &fixture.owner.root,
                trust(
                    &signer(),
                    fixture.withdrawals.scope_digest().fixture("scope"),
                ),
                fixture.head.clone(),
            )
            .fixture("open the platform-supported observed reader");
            assert_eq!(
                reader
                    .current_registry_view(/*now*/ 20)
                    .fixture("read the actual complete ACK chain")
                    .registry()
                    .snapshot(),
                fixture.registry.snapshot()
            );
            let path = fixture
                .owner
                .checkpoint_path(&fixture.checkpoint.operation_id, phase);
            let retained = fixture.directory.path().join("retained-observed-phase");
            fs::rename(&path, &retained)
                .fixture("retain the exact original phase outside its name");
            let before = fixture.checkpoint_files();
            let error = reader
                .current_registry_view(/*now*/ 20)
                .fixture_error("a read-only observer cannot repair an incomplete ACK chain");
            match phase {
                ArtifactPublicationPhaseV1::Acknowledged => assert!(matches!(
                    error,
                    ArtifactOwnerHostError::CurrentObservationUnsettled
                )),
                ArtifactPublicationPhaseV1::Prepared
                | ArtifactPublicationPhaseV1::PayloadDurable
                | ArtifactPublicationPhaseV1::RegistryDurable
                | ArtifactPublicationPhaseV1::WitnessDurable => {
                    assert!(matches!(error, ArtifactOwnerHostError::CheckpointGap));
                }
            }
            assert!(
                !path
                    .try_exists()
                    .fixture("observer leaves the original phase missing")
            );
            assert_eq!(fixture.checkpoint_files(), before);
            fs::rename(retained, path).fixture("restore the exact original inode and bytes");
            let restored = fixture.checkpoint_files();
            assert_eq!(
                reader
                    .current_registry_view(/*now*/ 20)
                    .fixture("observed reader rereads the restored complete chain")
                    .registry()
                    .snapshot(),
                fixture.registry.snapshot()
            );
            assert_eq!(fixture.checkpoint_files(), restored);
        }
    }
}

// Match LearningArtifactReadViewV1's original Linux-only public contract.
#[cfg(target_os = "linux")]
#[test]
fn original_read_view_keeps_failed_ack_phase_chain_fenced_after_restoration() {
    use std::os::unix::fs::MetadataExt;

    let fixture = AcknowledgedStore::new(/*complete_provenance*/ false);
    let open_reader = || {
        LearningArtifactReadViewV1::open_original(
            fixture.owner.root.clone(),
            fs::metadata(&fixture.owner.root)
                .fixture("original root metadata")
                .uid(),
            trust(
                &signer(),
                fixture.withdrawals.scope_digest().fixture("scope"),
            ),
            fixture.head.clone(),
            /*now*/ 20,
        )
        .fixture("read the complete original publication")
    };
    let reader = open_reader();
    let path = fixture.owner.checkpoint_path(
        &fixture.checkpoint.operation_id,
        ArtifactPublicationPhaseV1::Prepared,
    );
    let retained = fixture.directory.path().join("retained-original-prepared");
    fs::rename(&path, &retained).fixture("retain original Prepared while leaving ACK readable");
    let before = fixture.checkpoint_files();
    assert!(matches!(
        reader
            .read_original_registry(/*now*/ 20)
            .fixture_error("ACK cannot cover a missing original phase"),
        ArtifactOwnerHostError::CheckpointGap
    ));
    assert_eq!(fixture.checkpoint_files(), before);
    fs::rename(retained, path).fixture("restore the original Prepared inode and bytes");
    let restored = fixture.checkpoint_files();
    assert!(matches!(
        reader
            .read_original_registry(/*now*/ 20)
            .fixture_error("restoration cannot revive a failed reader"),
        ArtifactOwnerHostError::Indeterminate
    ));
    assert_eq!(
        open_reader()
            .read_original_registry(/*now*/ 20)
            .fixture("fresh view reads complete chain")
            .registry()
            .snapshot(),
        fixture.registry.snapshot()
    );
    assert_eq!(fixture.checkpoint_files(), restored);
}

#[cfg(windows)]
#[test]
fn ack_readback_requires_writable_flush_and_actual_retry_without_rewriting() {
    use std::os::windows::fs::OpenOptionsExt;

    const FILE_SHARE_READ: u32 = 0x0000_0001;
    for complete_provenance in [false, true] {
        let fixture = AcknowledgedStore::new(complete_provenance);
        let before = fixture.checkpoint_files();
        let blocker = OpenOptions::new()
            .read(/*read*/ true)
            .share_mode(FILE_SHARE_READ)
            .open(fixture.ack_path())
            .fixture("existing ACK denies a writable reopen");
        assert!(matches!(
            fixture
                .owner
                .reconcile_acknowledged_publication(&fixture.checkpoint),
            Err(ArtifactOwnerHostError::Indeterminate)
        ));
        assert_eq!(fixture.checkpoint_files(), before);
        drop(blocker);
        fixture
            .owner
            .reconcile_acknowledged_publication(&fixture.checkpoint)
            .fixture("actual retry flushes the same existing ACK");
        assert_eq!(fixture.checkpoint_files(), before);
    }
}
