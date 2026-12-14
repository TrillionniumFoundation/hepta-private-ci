//! Exact historical evidence, real file faults and the combined terminal bound.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn withdrawn_current_atomic_retry_preserves_fence_and_never_repairs_partial_canonical() {
    let mut fixture = current_pending(ArtifactPublicationPhaseV1::RegistryDurable, manifest());
    install_withdrawal(&mut fixture, "dataset", "actual-withdrawal");
    let canonical = withdrawn_path(fixture.directory.path(), &fixture.request.operation_id);
    let staging = canonical.with_extension("retiring");
    fs::create_dir(&staging).fixture("actual path obstruction");
    fixture
        .service
        .close_withdrawn_pending_current(&fixture.request, /*now*/ 21)
        .fixture_error("I/O failure must keep pending fence");
    assert_eq!(
        fixture.service.recovery_required(),
        Some(&fixture.request.operation_id)
    );
    assert!(!canonical.exists());
    fs::remove_dir(&staging).fixture("release obstruction");
    fs::write(&staging, b"partial non-authoritative staging").fixture("interrupted staging");
    let closed = fixture
        .service
        .close_withdrawn_pending_current(&fixture.request, /*now*/ 21)
        .fixture("same operation can retry through original atomic protocol");
    assert!(!staging.exists());
    let exact = fs::read(&canonical).fixture("exact terminal bytes");
    fs::hard_link(&canonical, &staging).fixture("actual installed-but-not-cleaned link");
    let config = reopening(&fixture, /*now*/ 22);
    drop(fixture.service);
    let mut reopened = LearningArtifactOwnerService::open(config.clone())
        .fixture("cold exact sync and cleanup before pending clears");
    assert!(!staging.exists());
    assert_eq!(fs::read(&canonical).fixture("canonical unchanged"), exact);
    assert_eq!(
        reopened
            .close_withdrawn_pending_current(&fixture.request, /*now*/ 22)
            .fixture("exact retry"),
        closed
    );
    fs::create_dir(&staging).fixture("cleanup obstruction after canonical commit");
    reopened
        .close_withdrawn_pending_current(&fixture.request, /*now*/ 22)
        .fixture_error("visible terminal alone is not sync success");
    assert_eq!(
        reopened.recovery_required(),
        Some(&fixture.request.operation_id)
    );
    fs::remove_dir(&staging).fixture("release cleanup obstruction");
    reopened
        .close_withdrawn_pending_current(&fixture.request, /*now*/ 22)
        .fixture("exact resync clears uncertainty");
    drop(reopened);
    fs::write(&canonical, &exact[..10]).fixture("external partial canonical");
    LearningArtifactOwnerService::open(config)
        .fixture_error("no repair authority for unknown terminal");
    assert_eq!(fs::read(canonical).fixture("partial retained"), exact[..10]);
}

#[test]
fn withdrawn_current_cold_recovery_replays_the_exact_cause_cut_and_publication_evidence() {
    enum Corruption {
        DifferentMatchingNotice,
        BeforeMatchingCut,
        CauseDigest,
        Prepared,
        Witness,
        Payload,
        Rollback,
        Fork,
        CompetingTerminal,
    }
    for corruption in [
        Corruption::DifferentMatchingNotice,
        Corruption::BeforeMatchingCut,
        Corruption::CauseDigest,
        Corruption::Prepared,
        Corruption::Witness,
        Corruption::Payload,
        Corruption::Rollback,
        Corruption::Fork,
        Corruption::CompetingTerminal,
    ] {
        let mut candidate = manifest();
        candidate
            .source_dataset_digests
            .push(digest("second-source"));
        let mut fixture = current_pending(ArtifactPublicationPhaseV1::WitnessDurable, candidate);
        install_withdrawal(&mut fixture, "unrelated", "earlier-unrelated");
        install_withdrawal(&mut fixture, "dataset", "first-withdrawal");
        install_withdrawal(&mut fixture, "second-source", "second-withdrawal");
        let closed = fixture
            .service
            .close_withdrawn_pending_current(&fixture.request, /*now*/ 21)
            .fixture("actual historical closure");
        let canonical = withdrawn_path(fixture.directory.path(), &fixture.request.operation_id);
        let mut config = reopening(&fixture, /*now*/ 22);
        match corruption {
            Corruption::DifferentMatchingNotice => {
                let snapshot = config.withdrawal_registry.snapshot();
                let second = &snapshot.records()[2];
                let mut bytes = fs::read(&canonical).fixture("canonical");
                let offset = b"HEPTA-ARTIFACT-CURRENT-WITHDRAWN-CLOSURE-V1\0".len();
                bytes[offset..offset + 8].copy_from_slice(&second.sequence.get().to_be_bytes());
                bytes[offset + 8..offset + 40]
                    .copy_from_slice(second.notice.dataset_digest.as_array());
                bytes[offset + 40..offset + 72].copy_from_slice(second.event_digest.as_array());
                fs::write(&canonical, bytes)
                    .fixture("another real matching notice is not the canonical first");
            }
            Corruption::BeforeMatchingCut => {
                let snapshot = config.withdrawal_registry.snapshot();
                let earlier = &snapshot.records()[0];
                let mut bytes = fs::read(&canonical).fixture("canonical");
                let cause_offset = b"HEPTA-ARTIFACT-CURRENT-WITHDRAWN-CLOSURE-V1\0".len();
                bytes[cause_offset..cause_offset + 8]
                    .copy_from_slice(&earlier.sequence.get().to_be_bytes());
                bytes[cause_offset + 40..cause_offset + 72]
                    .copy_from_slice(earlier.event_digest.as_array());
                let evidence_offset =
                    cause_offset + 72 + b"HEPTA-ARTIFACT-CURRENT-UNACK-CLOSURE-V1\0".len();
                bytes[evidence_offset + 3 * 32..evidence_offset + 4 * 32]
                    .copy_from_slice(earlier.chain_digest.as_array());
                bytes[evidence_offset + 4 * 32 + 8..evidence_offset + 4 * 32 + 16]
                    .copy_from_slice(&earlier.sequence.get().to_be_bytes());
                fs::write(&canonical, bytes)
                    .fixture("actual current has a later matching notice, claimed cut does not");
            }
            Corruption::CauseDigest => {
                let mut bytes = fs::read(&canonical).fixture("canonical");
                let offset = b"HEPTA-ARTIFACT-CURRENT-WITHDRAWN-CLOSURE-V1\0".len() + 8 + 32;
                bytes[offset] ^= 1;
                fs::write(&canonical, bytes).fixture("nonzero but unbound cause digest");
            }
            Corruption::Prepared => {
                let op = Digest32::of_bytes(fixture.request.operation_id.as_str().as_bytes());
                let path = fixture
                    .directory
                    .path()
                    .join("transactions")
                    .join(format!("{op}-0.checkpoint"));
                let bytes = fs::read_to_string(&path).fixture("actual Prepared checkpoint");
                let changed = bytes.replace(
                    &closed.checkpoint().withdrawal_head_digest.to_string(),
                    &digest("changed-original-cut").to_string(),
                );
                assert_ne!(changed, bytes);
                fs::write(path, changed).fixture("old prefix, not just final checkpoint");
            }
            Corruption::Witness => {
                let receipt = closed
                    .checkpoint()
                    .witness_receipt
                    .fixture("WitnessDurable receipt");
                let path = fixture.directory.path().join("witnesses").join(format!(
                    "{}-{}.witness",
                    fixture.request.signed_current_head.witness.generation.get(),
                    receipt.witness_digest
                ));
                fs::remove_file(path).fixture("remove actual witness bytes");
            }
            Corruption::Payload => {
                let manifest = &fixture.request.admission.validated_manifest.manifest;
                let path = fixture.directory.path().join("payloads").join(format!(
                    "{}-{}.bin",
                    manifest.artifact_id, manifest.bytes_digest
                ));
                fs::write(path, b"changed").fixture("same-length actual payload corruption");
            }
            Corruption::Rollback => {
                config.withdrawal_registry = fixture.config.withdrawal_registry.clone();
            }
            Corruption::Fork => {
                config.withdrawal_registry = advance(
                    &fixture.config.withdrawal_registry,
                    "dataset",
                    "different-real-notice",
                );
            }
            Corruption::CompetingTerminal => {
                fs::write(
                    closure_path(fixture.directory.path(), &fixture.request.operation_id),
                    b"unknown competing terminal",
                )
                .fixture("never prefer a terminal by scan order");
            }
        }
        let before = stored(fixture.directory.path());
        drop(fixture.service);
        LearningArtifactOwnerService::open(config)
            .fixture_error("cold source is not just a history label");
        assert_eq!(stored(fixture.directory.path()), before);
    }
}

#[test]
fn withdrawn_current_checks_actual_record_size_and_combined_terminal_inventory() {
    let mut candidate = manifest();
    candidate.lineage_digests = (0..1_024)
        .map(|index| digest(&format!("lineage-{index}")))
        .collect();
    let mut fixture = current_pending(ArtifactPublicationPhaseV1::WitnessDurable, candidate);
    install_withdrawal(&mut fixture, "dataset", "actual-withdrawal");
    let before = stored(fixture.directory.path());
    assert!(matches!(
        fixture
            .service
            .close_withdrawn_pending_current(&fixture.request, /*now*/ 21),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::Capacity
        ))
    ));
    assert_eq!(stored(fixture.directory.path()), before);
    assert_eq!(
        fixture.service.recovery_required(),
        Some(&fixture.request.operation_id)
    );

    let mut fixture = current_pending(ArtifactPublicationPhaseV1::WitnessDurable, manifest());
    install_withdrawal(&mut fixture, "dataset", "actual-withdrawal");
    fixture
        .service
        .close_withdrawn_pending_current(&fixture.request, /*now*/ 21)
        .fixture("one actual bounded terminal");
    let extensions = ["retired", "current-closed", "current-withdrawn"];
    // These additional entries are namespace pressure, not valid publication
    // histories. The shared resource guard must count all three before decode.
    for index in 0..4_095 {
        let digest = digest(&format!("bounded-inventory-{index}"));
        let extension = extensions[index % extensions.len()];
        fs::write(
            fixture
                .directory
                .path()
                .join("transactions")
                .join(format!("{digest}.{extension}")),
            b"",
        )
        .fixture("bounded regular namespace entry");
    }
    assert_eq!(
        fixture
            .service
            .host
            .validate_terminal_inventory()
            .fixture("combined bound"),
        4_096
    );
    assert!(matches!(
        fixture.service.host.require_terminal_record_capacity(),
        Err(ArtifactOwnerHostError::Capacity)
    ));
    let extra = digest("one-beyond-combined-bound");
    let path = fixture
        .directory
        .path()
        .join("transactions")
        .join(format!("{extra}.current-withdrawn"));
    fs::write(&path, b"").fixture("one excess namespace entry");
    assert!(matches!(
        fixture.service.host.validate_terminal_inventory(),
        Err(ArtifactOwnerHostError::Capacity)
    ));
    fs::remove_file(path).fixture("restore exactly bounded inventory");
    let duplicate = digest("bounded-inventory-0");
    fs::write(
        fixture
            .directory
            .path()
            .join("transactions")
            .join(format!("{duplicate}.current-closed")),
        b"",
    )
    .fixture("second terminal kind for same operation digest");
    fixture
        .service
        .host
        .validate_terminal_inventory()
        .fixture_error("mutual exclusion, not scan preference");
}
