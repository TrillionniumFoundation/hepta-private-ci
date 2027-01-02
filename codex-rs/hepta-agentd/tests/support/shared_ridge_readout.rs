//! Real g2 readout, actual durable files and current-owner failure boundaries.
use super::*;
use codex_hepta_agentd::RidgeReadoutFilesV1;
use codex_hepta_agentd::RidgeReadoutHistoryV1;
use codex_hepta_agentd::RidgeReadoutRecordKindV1;
use codex_hepta_agentd::RidgeReadoutSlotV1;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use tracing::instrument::WithSubscriber;

pub(super) struct Files {
    root: tempfile::TempDir,
    capacity: usize,
}
impl Files {
    pub(super) fn new(capacity: usize) -> Self {
        Self {
            root: tempfile::tempdir().unwrap(),
            capacity,
        }
    }
    fn file(&self, name: &str) -> File {
        let mut options = OpenOptions::new();
        options.read(true).write(true).create(true).truncate(false);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.mode(0o600);
        }
        options.open(self.root.path().join(name)).unwrap()
    }
    pub(super) fn handles(&self) -> RidgeReadoutFilesV1 {
        RidgeReadoutFilesV1 {
            journal: self.file("journal"),
            witness: self.file("witness"),
            record_capacity: self.capacity,
        }
    }
    fn bytes(&self, name: &str) -> Vec<u8> {
        std::fs::read(self.root.path().join(name)).unwrap()
    }
    fn replace(&self, name: &str, bytes: &[u8]) {
        let mut file = self.file(name);
        file.set_len(0).unwrap();
        file.write_all(bytes).unwrap();
        file.sync_all().unwrap();
    }
}
pub(super) async fn open(r: &Ready, files: &Files) -> RidgeReadoutSlotV1 {
    r.host
        .open_ridge_readout_slot_v1(
            id("readout-slot"),
            r.parent().await,
            files.handles(),
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap()
}
async fn reopen_ready(r: Ready) -> Ready {
    let Ready {
        _root,
        store,
        memory_owner,
        current,
        experiment,
        host,
        publication,
        owner,
        request,
        pin,
    } = r;
    drop(host);
    drop(store);
    drop(owner);
    let store = reopen(&_root, &current).await;
    let host = super::host(store.clone(), &current);
    let owner = LearningArtifactOwnerService::open(publication.config.clone()).unwrap();
    let Experiment {
        _files,
        owner: ledger,
        dataset,
        records,
        signed,
    } = experiment;
    let frontier = ledger.witness_frontier().unwrap();
    drop(ledger);
    let experiment = Experiment {
        owner: _files.recover_writer(64, frontier),
        _files,
        dataset,
        records,
        signed,
    };
    Ready {
        _root,
        store,
        memory_owner,
        current,
        experiment,
        host,
        publication,
        owner,
        request,
        pin,
    }
}

#[tokio::test]
async fn readout_real_forward_cold_owner_reopen_exact_readback_and_epoch_aba() {
    let r = Ready::new(500).await;
    let files = Files::new(32);
    let registry = r.owner.registry().snapshot();
    let records = r.experiment.owner.records().unwrap();
    let (snapshot, payload) = r.publication.parameter_files(&r.owner, &r.request);
    let mut reference = r
        .host
        .load_ridge(
            &r.pin,
            &r.experiment.owner,
            &r.owner,
            &r.request,
            snapshot,
            payload,
            50,
        )
        .await
        .unwrap();
    let expected = r
        .host
        .predict_ridge(
            &mut reference,
            &r.experiment.owner,
            &r.owner,
            id("readout-query"),
            &[-fixture::Q, 0, 0],
            50,
        )
        .await
        .unwrap();
    drop(reference);
    let mut slot = open(&r, &files).await;
    let initial = slot.version().unwrap();
    let pending = slot
        .begin(
            &initial,
            id("readout-operation"),
            id("readout-query"),
            &[-fixture::Q, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    assert!(
        slot.advance_epoch(&initial, &r.experiment.owner, &r.owner, 50)
            .await
            .is_err()
    );
    let output = slot
        .complete(&pending, &r.experiment.owner, &r.owner, 50)
        .await
        .unwrap();
    assert_eq!(output.output, expected);
    let history = slot.history();
    assert_eq!(history.records.len(), 3);
    assert_eq!(r.owner.registry().snapshot(), registry);
    assert_eq!(r.experiment.owner.records().unwrap(), records);
    drop(slot);
    let r = reopen_ready(r).await;
    let mut slot = open(&r, &files).await;
    assert_eq!(slot.version().unwrap().epoch(), 2);
    assert!(
        slot.begin(
            &initial,
            id("stale-epoch"),
            id("stale-query"),
            &[0, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50
        )
        .await
        .is_err()
    );
    let actual = slot
        .readback(
            &id("readout-operation"),
            &id("readout-query"),
            &[-fixture::Q, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(actual, output);
    assert_eq!(&slot.history().records[..3], history.records.as_slice());
    assert!(
        slot.readback(
            &id("readout-operation"),
            &id("different-query"),
            &[-fixture::Q, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50
        )
        .await
        .is_err()
    );
    assert!(slot.version().is_err());
}

#[tokio::test]
async fn readout_pending_is_durable_and_recovery_reserves_abort_and_epoch() {
    let r = Ready::new(500).await;
    let files = Files::new(4);
    let mut slot = open(&r, &files).await;
    let version = slot.version().unwrap();
    let pending = slot
        .begin(
            &version,
            id("pending-operation"),
            id("pending-query"),
            &[0, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let history = slot.history();
    assert_eq!(
        history.records.last().unwrap().kind,
        RidgeReadoutRecordKindV1::Begin
    );
    drop(slot);
    let mut slot = open(&r, &files).await;
    assert_eq!(
        slot.history()
            .records
            .iter()
            .map(|x| x.kind.clone())
            .collect::<Vec<_>>(),
        vec![
            RidgeReadoutRecordKindV1::Bootstrap,
            RidgeReadoutRecordKindV1::Begin,
            RidgeReadoutRecordKindV1::Aborted,
            RidgeReadoutRecordKindV1::EpochAdvance
        ]
    );
    assert_eq!(slot.version().unwrap().epoch(), 2);
    assert!(
        slot.complete(&pending, &r.experiment.owner, &r.owner, 50)
            .await
            .is_err()
    );
    assert!(slot.version().is_err());
    drop(slot);
    let history = RidgeReadoutHistoryV1::recover(files.handles(), &id("readout-slot")).unwrap();
    assert_eq!(history.records.len(), 4);
    assert!(
        r.host
            .open_ridge_readout_slot_v1(
                id("readout-slot"),
                r.parent().await,
                files.handles(),
                &r.experiment.owner,
                &r.owner,
                50
            )
            .await
            .is_err()
    );
    assert_eq!(
        RidgeReadoutHistoryV1::recover(files.handles(), &id("readout-slot")).unwrap(),
        history
    );
}

#[tokio::test]
async fn readout_duplicate_descriptors_and_partial_pair_overlap_do_not_unlock_owner() {
    let r = Ready::new(500).await;
    let files = Files::new(32);
    let original = files.handles();
    let duplicate = RidgeReadoutFilesV1 {
        journal: original.journal.try_clone().unwrap(),
        witness: original.witness.try_clone().unwrap(),
        record_capacity: 32,
    };
    let overlap = RidgeReadoutFilesV1 {
        journal: original.journal.try_clone().unwrap(),
        witness: files.file("other-witness"),
        record_capacity: 32,
    };
    let swapped = RidgeReadoutFilesV1 {
        journal: original.witness.try_clone().unwrap(),
        witness: original.journal.try_clone().unwrap(),
        record_capacity: 32,
    };
    let mut slot = r
        .host
        .open_ridge_readout_slot_v1(
            id("readout-slot"),
            r.parent().await,
            original,
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    for other in [duplicate, overlap, swapped] {
        assert!(RidgeReadoutHistoryV1::recover(other, &id("readout-slot")).is_err());
    }
    let version = slot.version().unwrap();
    let pending = slot
        .begin(
            &version,
            id("after-dup"),
            id("after-dup-query"),
            &[fixture::Q, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    slot.complete(&pending, &r.experiment.owner, &r.owner, 50)
        .await
        .unwrap();
    drop(slot);
    let copy = Files::new(32);
    copy.replace("journal", &files.bytes("journal"));
    copy.replace("witness", &files.bytes("witness"));
    assert!(RidgeReadoutHistoryV1::recover(copy.handles(), &id("readout-slot")).is_err());
    assert_eq!(
        RidgeReadoutHistoryV1::recover(files.handles(), &id("readout-slot"))
            .unwrap()
            .records
            .len(),
        3
    );
}

#[tokio::test]
async fn readout_complete_lost_ack_is_recovered_without_a_second_completion() {
    let r = Ready::new(500).await;
    let files = Files::new(32);
    let mut slot = open(&r, &files).await;
    let pending = slot
        .begin(
            &slot.version().unwrap(),
            id("lost-ack"),
            id("lost-ack-query"),
            &[-fixture::Q, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let version_before_observation = slot.version().unwrap();
    assert!(slot.qualification_file_bytes(0).is_err());
    assert!(slot.qualification_file_bytes(1024 * 1024 + 1).is_err());
    assert_eq!(slot.version().unwrap(), version_before_observation);
    let (_, witness_before_completion) = slot.qualification_file_bytes(1024 * 1024).unwrap();
    let output = slot
        .complete(&pending, &r.experiment.owner, &r.owner, 50)
        .await
        .unwrap();
    let (journal_completed, witness_completed) =
        slot.qualification_file_bytes(1024 * 1024).unwrap();
    drop(slot);
    // Real file fault image: complete journal frame persisted, independent
    // witness still at the immediately previous acknowledged begin.
    files.replace("witness", &witness_before_completion);
    let history = RidgeReadoutHistoryV1::recover(files.handles(), &id("readout-slot")).unwrap();
    assert_eq!(history.records.last(), Some(&output.receipt));
    assert_eq!(files.bytes("journal"), journal_completed);
    assert_eq!(files.bytes("witness"), witness_completed);
    let mut slot = open(&r, &files).await;
    let actual = slot
        .readback(
            &id("lost-ack"),
            &id("lost-ack-query"),
            &[-fixture::Q, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(actual, output);
    assert_eq!(
        slot.history()
            .records
            .iter()
            .filter(|r| r.kind == RidgeReadoutRecordKindV1::Complete)
            .count(),
        1
    );
}

#[tokio::test]
async fn readout_partial_tail_repair_requires_the_real_witness_prefix() {
    let r = Ready::new(500).await;
    let files = Files::new(32);
    let slot = open(&r, &files).await;
    let history = slot.history();
    drop(slot);
    let original = files.bytes("journal");
    let mut partial = original.clone();
    partial.extend_from_slice(&[0, 0, 0]);
    files.replace("journal", &partial);
    assert_eq!(
        RidgeReadoutHistoryV1::recover(files.handles(), &id("readout-slot")).unwrap(),
        history
    );
    assert_eq!(files.bytes("journal"), original);
    let truncated = &original[..original.len() - 1];
    files.replace("journal", truncated);
    assert!(RidgeReadoutHistoryV1::recover(files.handles(), &id("readout-slot")).is_err());
    assert_eq!(files.bytes("journal"), truncated);
    files.replace("journal", &original);
    let mut corrupt = original.clone();
    *corrupt.last_mut().unwrap() ^= 1;
    files.replace("journal", &corrupt);
    assert!(RidgeReadoutHistoryV1::recover(files.handles(), &id("readout-slot")).is_err());
    assert_eq!(files.bytes("journal"), corrupt);
}

#[tokio::test]
async fn readout_withdrawal_closes_output_but_keeps_exact_committed_history() {
    let r = Ready::new(500).await;
    let files = Files::new(32);
    let mut slot = open(&r, &files).await;
    let pending = slot
        .begin(
            &slot.version().unwrap(),
            id("withdrawn-result"),
            id("withdrawn-query"),
            &[0, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let output = slot
        .complete(&pending, &r.experiment.owner, &r.owner, 50)
        .await
        .unwrap();
    let history = slot.history();
    r.store
        .revoke_shared_experience(&r.memory_owner, &r.current)
        .await
        .unwrap();
    let denied = slot
        .readback(
            &id("withdrawn-result"),
            &id("withdrawn-query"),
            &[0, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap_err();
    match denied {
        codex_hepta_agentd::RidgeReadoutErrorV1::CommittedUnavailable { receipt, .. } => {
            assert_eq!(*receipt, output.receipt)
        }
        other => panic!("must preserve committed receipt: {other}"),
    }
    assert!(slot.version().is_err());
    assert_eq!(slot.history(), history);
    assert_eq!(history.records.last(), Some(&output.receipt));
    drop(slot);
    assert_eq!(
        RidgeReadoutHistoryV1::recover(files.handles(), &id("readout-slot")).unwrap(),
        history
    );
    let (snapshot, payload) = r.publication.parameter_files(&r.owner, &r.request);
    assert!(
        r.host
            .read_current_published_ridge_parent(
                &r.pin,
                &r.experiment.owner,
                &r.owner,
                &r.request,
                snapshot,
                payload,
                50
            )
            .await
            .is_err()
    );
}

#[tokio::test]
async fn readout_wrong_real_memory_and_artifact_owners_and_expired_ancestor_fail() {
    let r = Ready::new(60).await;
    let files = Files::new(32);
    let slot = open(&r, &files).await;
    let history = slot.history();
    drop(slot);
    let (_root, store) = super::descendant::cloned_store(&r).await;
    let other = super::host(store, &r.current);
    let (snapshot, payload) = r.publication.parameter_files(&r.owner, &r.request);
    let parent = other
        .read_current_published_ridge_parent(
            &r.pin,
            &r.experiment.owner,
            &r.owner,
            &r.request,
            snapshot,
            payload,
            50,
        )
        .await
        .unwrap();
    assert!(
        other
            .open_ridge_readout_slot_v1(
                id("readout-slot"),
                parent,
                files.handles(),
                &r.experiment.owner,
                &r.owner,
                50
            )
            .await
            .is_err()
    );
    assert_eq!(
        RidgeReadoutHistoryV1::recover(files.handles(), &id("readout-slot")).unwrap(),
        history
    );

    let mut slot = open(&r, &files).await;
    let foreign = publication::PublicationFixture::new(id("other-readout-trainer"));
    let owner = LearningArtifactOwnerService::open(foreign.config.clone()).unwrap();
    assert!(
        slot.begin(
            &slot.version().unwrap(),
            id("wrong-artifact"),
            id("wrong-artifact-query"),
            &[0, 0, 0],
            &r.experiment.owner,
            &owner,
            50
        )
        .await
        .is_err()
    );
    assert!(slot.version().is_err());
    drop(slot);
    let mut slot = open(&r, &files).await;
    let endpoint = slot
        .begin(
            &slot.version().unwrap(),
            id("expiry-endpoint"),
            id("expiry-endpoint-query"),
            &[0, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    slot.complete(&endpoint, &r.experiment.owner, &r.owner, 60)
        .await
        .unwrap();
    let pending = slot
        .begin(
            &slot.version().unwrap(),
            id("expiring"),
            id("expiring-query"),
            &[0, 0, 0],
            &r.experiment.owner,
            &r.owner,
            60,
        )
        .await
        .unwrap();
    assert!(
        slot.complete(&pending, &r.experiment.owner, &r.owner, 70)
            .await
            .is_err()
    );
    assert!(slot.version().is_err());
    assert_eq!(
        slot.history().records.last().unwrap().kind,
        RidgeReadoutRecordKindV1::Begin
    );
}

#[tokio::test]
async fn readout_cancel_during_post_forward_owner_read_keeps_durable_pending() {
    let r = Ready::new(500).await;
    let files = Files::new(32);
    let mut slot = open(&r, &files).await;
    let pending = slot
        .begin(
            &slot.version().unwrap(),
            id("cancelled"),
            id("cancelled-query"),
            &[-fixture::Q, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let observer =
        super::descendant::WorkerPhaseObserver::new("hepta.ridge.readout.post_forward_sources");
    let release = observer.release_guard();
    {
        let future = slot
            .complete(&pending, &r.experiment.owner, &r.owner, 50)
            .with_subscriber(observer.subscriber());
        tokio::pin!(future);
        tokio::select! {
            biased;
            _=observer.notify.notified()=>{},
            result=&mut future=>panic!("must cancel at post-forward source read, success={}",result.is_ok()),
        }
    }
    observer.assert_observed();
    drop(release);
    assert!(slot.version().is_err());
    let history = slot.history();
    assert_eq!(
        history.records.last().unwrap().kind,
        RidgeReadoutRecordKindV1::Begin
    );
    assert!(
        !history
            .records
            .iter()
            .any(|r| r.kind == RidgeReadoutRecordKindV1::Complete)
    );
    drop(slot);
    let slot = open(&r, &files).await;
    assert_eq!(
        slot.history()
            .records
            .iter()
            .map(|r| r.kind.clone())
            .collect::<Vec<_>>(),
        vec![
            RidgeReadoutRecordKindV1::Bootstrap,
            RidgeReadoutRecordKindV1::Begin,
            RidgeReadoutRecordKindV1::Aborted,
            RidgeReadoutRecordKindV1::EpochAdvance
        ]
    );
}

#[tokio::test]
async fn readout_ledger_correction_and_unlearning_close_pending_use() {
    for unlearning in [false, true] {
        let mut r = Ready::new(500).await;
        let files = Files::new(32);
        let mut slot = open(&r, &files).await;
        let pending = slot
            .begin(
                &slot.version().unwrap(),
                id("ledger-pending"),
                id("ledger-query"),
                &[0, 0, 0],
                &r.experiment.owner,
                &r.owner,
                50,
            )
            .await
            .unwrap();
        let artifact = slot.history().binding.artifact_id;
        let owner = &mut r.experiment.owner;
        if unlearning {
            let request = UnlearningLineageRequestV1 {
                record_id: id("readout-unlearn"),
                lineage_id: id("readout-lineage"),
                source_record_id: id("first.decision"),
                dataset_snapshot_id: r.experiment.dataset.snapshot.snapshot_id.clone(),
                dataset_digest: r.experiment.dataset.snapshot.dataset_digest,
                artifact_id: artifact,
                reason_digest: digest("readout-withdrawal"),
            };
            let evidence = sign(
                owner.verifier(),
                "privacy-owner",
                LearningEvidenceRoleV1::UnlearningAuthority,
                &unlearning_signing_payload_v1(&request),
            );
            let head = owner.witness_frontier().unwrap().anchor.chain_digest;
            owner
                .append_unlearning(head, request, &r.experiment.dataset, &evidence, 50)
                .unwrap();
        } else {
            let mut correction = outcome(
                "first.corrected",
                "first.corrected.outcome",
                Some("first.outcome"),
                1,
            );
            correction.episode_id = id("first.episode");
            let evidence = sign(
                owner.verifier(),
                "observer",
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&correction),
            );
            let head = owner.witness_frontier().unwrap().anchor.chain_digest;
            owner
                .append_outcome(head, correction, &evidence, 50)
                .unwrap();
        }
        assert!(
            slot.complete(&pending, &r.experiment.owner, &r.owner, 50)
                .await
                .is_err()
        );
        assert!(slot.version().is_err());
        assert_eq!(
            slot.history().records.last().unwrap().kind,
            RidgeReadoutRecordKindV1::Begin
        );
    }
}
#[tokio::test]
async fn readout_wrong_ledger_binding_and_insufficient_begin_reservation_fail() {
    let r = Ready::new(500).await;
    let files = Files::new(32);
    let mut slot = open(&r, &files).await;
    let other_files = Fixture::new();
    let binding = digest("readout-other-ledger");
    let backend = DurableLedger::create(other_files.file("ledger"), binding, 64).unwrap();
    let witness = LedgerWitnessStore::create(other_files.file("witness"), binding).unwrap();
    let (root, signed) = support::signed_trust_fixture();
    let trust = activate_learning_trust(&root, signed, None, 50).unwrap();
    let other = LedgerWriter::from_durable(
        backend,
        witness,
        trust,
        &other_files.directory(),
        &other_files.directory(),
    )
    .unwrap();
    assert_ne!(other.binding_digest(), r.experiment.owner.binding_digest());
    assert!(
        slot.begin(
            &slot.version().unwrap(),
            id("wrong-ledger"),
            id("wrong-ledger-query"),
            &[0, 0, 0],
            &other,
            &r.owner,
            50
        )
        .await
        .is_err()
    );
    assert!(slot.version().is_err());
    let files = Files::new(3);
    let mut slot = open(&r, &files).await;
    let history = slot.history();
    assert!(
        slot.begin(
            &slot.version().unwrap(),
            id("capacity"),
            id("capacity-query"),
            &[0, 0, 0],
            &r.experiment.owner,
            &r.owner,
            50
        )
        .await
        .is_err()
    );
    assert_eq!(slot.history(), history);
    assert!(slot.version().is_err());
}
