//! The real CellHead loader must still validate a caller's duplicate snapshot.
use super::*;

#[test]
fn cell_head_duplicate_snapshot_is_byte_bound_and_withdrawal_still_closes_use() {
    let candidate = candidate();
    let head = candidate.head().clone();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let publish = request(&fixture, &owner, &candidate, &[]);
    let manifest = publish.admission.validated_manifest.clone();
    let prepared = PreparedCellHeadPublicationV1::prepare(&candidate, &source(), publish).fixture();
    let ack = prepared.publish(&mut owner, /*now*/ 50).fixture();
    let receipt = owner.current_registry_view(/*now*/ 50).fixture().receipt();
    let snapshot = fixture.directory.path().join("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ));
    let original = std::fs::read(snapshot).fixture();
    let duplicate = fixture.directory.path().join("caller-snapshot-copy");
    std::fs::write(&duplicate, &original).fixture();
    let (_, payload) = fixture.files_for_payload(
        &owner,
        &manifest.manifest.artifact_id,
        manifest.manifest.bytes_digest,
    );
    let mut loaded = LoadedPublishedCellHeadV1::load(
        &owner,
        std::fs::File::open(&duplicate).fixture(),
        payload,
        manifest.clone(),
        &source(),
        /*now*/ 50,
    )
    .fixture();
    let features = batch(&head);
    let expected = head.evaluate(&features).fixture();
    assert_eq!(
        loaded.predict(&owner, &features, /*now*/ 50).fixture(),
        expected
    );

    let mut changed = original;
    changed[0] ^= 1;
    std::fs::write(&duplicate, changed).fixture();
    let (_, payload) = fixture.files_for_payload(
        &owner,
        &manifest.manifest.artifact_id,
        manifest.manifest.bytes_digest,
    );
    assert!(matches!(
        LoadedPublishedCellHeadV1::load(
            &owner,
            std::fs::File::open(&duplicate).fixture(),
            payload,
            manifest,
            &source(),
            /*now*/ 50,
        ),
        Err(CellHeadPublicationErrorV1::Pin(
            PinnedCandidateLoadError::Storage(
                codex_hepta_learning_artifacts::ArtifactStorageError::Corrupt
            )
        ))
    ));
    assert_eq!(
        owner.current_registry_view(/*now*/ 50).fixture().receipt(),
        receipt
    );
    assert_eq!(
        prepared.acknowledged_receipt(&owner).fixture(),
        Some(ack.clone())
    );
    assert_eq!(
        loaded.predict(&owner, &features, /*now*/ 50).fixture(),
        expected
    );

    withdraw(&mut owner);
    assert!(loaded.predict(&owner, &features, /*now*/ 51).is_err());
    assert!(matches!(
        loaded.predict(&owner, &features, /*now*/ 52),
        Err(CellHeadPublicationErrorV1::Pin(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert_eq!(prepared.acknowledged_receipt(&owner).fixture(), Some(ack));
}
