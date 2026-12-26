use super::*;
use crate::ArtifactEvent;
use crate::ArtifactKind;
use crate::ArtifactManifest;
use crate::ArtifactRegistry;
use crate::ArtifactStorageError;
use crate::CreateOnlyArtifactFile;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use crate::write_candidate_payload;
use crate::write_registry_snapshot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::cell::Cell;

fn candidate(accounting: &Arc<ArtifactPinAccountingV1>) -> AccountedRevalidatingCandidateV1 {
    let directory = artifact_test_dir();
    let bytes = b"accounted payload";
    let manifest = ArtifactManifest {
        artifact_id: StableId::new("accounted").fixture("artifact identity"),
        kind: ArtifactKind::Policy,
        generation: Generation::new(/*value*/ 1).fixture("generation"),
        predecessor_id: None,
        content_digest: Digest32::of_bytes(bytes),
        objective_digest: Digest32::of_bytes(b"objective"),
        support_digest: Digest32::of_bytes(b"support"),
        producer_id: StableId::new("producer").fixture("producer identity"),
        compatibility_digest: Digest32::of_bytes(b"compatibility"),
        encoded_size_bytes: bytes.len() as u64,
    };
    let mut registry = ArtifactRegistry::new();
    registry
        .append(ArtifactEvent::Register {
            event_id: StableId::new("registration").fixture("event identity"),
            manifest: manifest.clone(),
        })
        .fixture("register exact manifest");
    write_candidate_payload(
        CreateOnlyArtifactFile::create(directory.path().join("payload")).fixture("payload file"),
        &registry,
        &manifest.artifact_id,
        bytes,
    )
    .fixture("persist fixture payload");
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(directory.path().join("snapshot")).fixture("snapshot file"),
        &registry,
        Digest32::of_bytes(b"retained host binding"),
    )
    .fixture("persist exact snapshot");
    load_accounted_pinned_candidate_v1(
        File::open(directory.path().join("snapshot")).fixture("open snapshot"),
        File::open(directory.path().join("payload")).fixture("open payload"),
        PinnedCandidateSpec {
            registry_receipt: receipt,
            manifest,
        },
        Arc::clone(accounting),
    )
    .fixture("load independently pinned candidate")
    .into_revalidating()
}

#[test]
fn current_view_acquisition_error_closes_accounted_candidate_without_consuming() {
    let accounting = Arc::new(ArtifactPinAccountingV1::new());
    let mut candidate = candidate(&accounting);
    let consumed = Cell::new(false);
    let result = candidate.with_current_result(
        Err(PinnedCandidateLoadError::Storage(
            ArtifactStorageError::Corrupt,
        )),
        /*now*/ 20,
        |_| consumed.set(true),
    );
    assert!(matches!(
        result,
        Err(AccountedPinnedCandidateError::Load(
            PinnedCandidateLoadError::Storage(ArtifactStorageError::Corrupt)
        ))
    ));
    assert!(!consumed.get());
    assert!(matches!(
        candidate.with_current_result(
            Err(PinnedCandidateLoadError::Ineligible),
            /*now*/ 20,
            |_| consumed.set(true)
        ),
        Err(AccountedPinnedCandidateError::Load(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert!(!consumed.get());
    let metrics = accounting.metrics().fixture("remaining local pin");
    assert_eq!(metrics.active_pins, 1);
    assert_eq!(metrics.pending_erasure_bytes, 0);
    drop(candidate);
    assert_eq!(accounting.metrics(), Ok(ArtifactPinMetricsV1::default()));
}

#[test]
fn ineligible_view_acquisition_marks_one_pin_and_drop_releases_it() {
    let accounting = Arc::new(ArtifactPinAccountingV1::new());
    let mut candidate = candidate(&accounting);
    let consumed = Cell::new(false);
    assert!(matches!(
        candidate.with_current_result(
            Err(PinnedCandidateLoadError::Ineligible),
            /*now*/ 20,
            |_| consumed.set(true)
        ),
        Err(AccountedPinnedCandidateError::Load(
            PinnedCandidateLoadError::Ineligible
        ))
    ));
    let before = accounting.metrics().fixture("pending local erasure");
    assert_eq!(before.active_pins, 1);
    assert_eq!(before.pinned_bytes, b"accounted payload".len() as u64);
    assert_eq!(before.pending_erasure_bytes, before.pinned_bytes);
    assert!(matches!(
        candidate.with_current_result(
            Err(PinnedCandidateLoadError::Ineligible),
            /*now*/ 20,
            |_| consumed.set(true)
        ),
        Err(AccountedPinnedCandidateError::Load(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert!(!consumed.get());
    assert_eq!(accounting.metrics(), Ok(before));
    drop(candidate);
    assert_eq!(accounting.metrics(), Ok(ArtifactPinMetricsV1::default()));
}
