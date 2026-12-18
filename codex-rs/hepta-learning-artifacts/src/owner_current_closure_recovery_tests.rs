//! Cold reconciliation, real file faults and bounded canonical records.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn current_closure_atomic_recovery_and_corrupt_canonical_keep_original_fences() {
    let mut fixture = current_pending(ArtifactPublicationPhaseV1::RegistryDurable, manifest());
    let next = advance(
        fixture.service.withdrawal_registry(),
        "unrelated",
        "advance",
    );
    fixture
        .service
        .install_withdrawal_frontier(next)
        .fixture("advance");
    let canonical = closure_path(fixture.directory.path(), &fixture.request.operation_id);
    let staging = canonical.with_extension("retiring");
    fs::create_dir(&staging).fixture("real path obstruction");
    fixture
        .service
        .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 21)
        .fixture_error("storage uncertainty stays fenced");
    assert_eq!(
        fixture.service.recovery_required(),
        Some(&fixture.request.operation_id)
    );
    assert!(!canonical.exists());
    fs::remove_dir(&staging).fixture("release test-only obstruction");
    fs::write(&staging, b"interrupted non-authoritative prefix")
        .fixture("interrupted staging bytes");
    let closed = fixture
        .service
        .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 21)
        .fixture("retry replaces only staging");
    assert!(!staging.exists());
    let exact = fs::read(&canonical).fixture("canonical history");
    fs::hard_link(&canonical, &staging).fixture("actual installed-link interruption");
    let mut config = fixture.config.clone();
    config.now = 22;
    config.withdrawal_registry = fixture.service.withdrawal_registry().clone();
    config.required_current_head = Some(fixture.request.signed_current_head.clone());
    drop(fixture.service);
    let mut reopened = LearningArtifactOwnerService::open(config.clone())
        .fixture("sync existing exact history and remove staging link");
    assert!(!staging.exists());
    assert_eq!(
        fs::read(&canonical).fixture("same canonical history"),
        exact
    );
    assert_eq!(
        reopened
            .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 22)
            .fixture("same historical result"),
        closed
    );
    fs::create_dir(&staging).fixture("cleanup obstruction after canonical installation");
    reopened
        .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 22)
        .fixture_error("invalid staging entry cannot clear uncertainty");
    assert_eq!(
        reopened.recovery_required(),
        Some(&fixture.request.operation_id)
    );
    fs::remove_dir(&staging).fixture("release cleanup obstruction");
    reopened
        .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 22)
        .fixture("exact retry clears uncertainty only after sync");
    drop(reopened);
    fs::write(&canonical, &exact[..10]).fixture("external partial canonical corruption");
    LearningArtifactOwnerService::open(config)
        .fixture_error("partial final record has no automatic repair authority");
    assert_eq!(
        fs::read(canonical).fixture("corruption retained"),
        exact[..10]
    );
}

#[test]
fn current_closure_rechecks_full_checkpoint_prefix_and_real_witness_on_cold_open() {
    enum Corruption {
        PreparedCut,
        Witness,
        WithdrawalRollback,
        WithdrawalFork,
    }
    for corruption in [
        Corruption::PreparedCut,
        Corruption::Witness,
        Corruption::WithdrawalRollback,
        Corruption::WithdrawalFork,
    ] {
        let mut fixture = current_pending(ArtifactPublicationPhaseV1::WitnessDurable, manifest());
        let next = advance(
            fixture.service.withdrawal_registry(),
            "unrelated",
            "advance",
        );
        fixture
            .service
            .install_withdrawal_frontier(next)
            .fixture("advance");
        let closed = fixture
            .service
            .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 21)
            .fixture("actual closure");
        let mut config = fixture.config.clone();
        config.now = 22;
        config.withdrawal_registry = fixture.service.withdrawal_registry().clone();
        config.required_current_head = Some(fixture.request.signed_current_head.clone());
        match corruption {
            Corruption::PreparedCut => {
                let op = Digest32::of_bytes(fixture.request.operation_id.as_str().as_bytes());
                let path = fixture
                    .directory
                    .path()
                    .join("transactions")
                    .join(format!("{op}-0.checkpoint"));
                let bytes = fs::read_to_string(&path).fixture("original Prepared");
                let changed = bytes.replace(
                    &closed.checkpoint.withdrawal_head_digest.to_string(),
                    &digest("changed-prefix").to_string(),
                );
                assert_ne!(changed, bytes);
                fs::write(path, changed).fixture("corrupt original prefix, not latest checkpoint");
            }
            Corruption::Witness => {
                let path = fixture.directory.path().join("witnesses").join(format!(
                    "{}-{}.witness",
                    fixture.request.signed_current_head.witness.generation.get(),
                    closed.witness_receipt.witness_digest
                ));
                let mut bytes = fs::read(&path).fixture("real witness");
                bytes[0] ^= 1;
                fs::write(path, bytes).fixture("corrupt actual witness");
            }
            Corruption::WithdrawalRollback => {
                config.withdrawal_registry = fixture.config.withdrawal_registry.clone();
            }
            Corruption::WithdrawalFork => {
                config.withdrawal_registry = advance(
                    &fixture.config.withdrawal_registry,
                    "other-unrelated",
                    "different-notice",
                );
            }
        }
        let before = stored(fixture.directory.path());
        drop(fixture.service);
        LearningArtifactOwnerService::open(config)
            .fixture_error("history is not a caller-authored authority label");
        assert_eq!(stored(fixture.directory.path()), before);
    }
}

#[test]
fn current_closure_record_capacity_refuses_a_legal_large_manifest_without_truncation() {
    let mut candidate = manifest();
    candidate.lineage_digests = (0..1_024)
        .map(|index| digest(&format!("lineage-{index}")))
        .collect();
    let mut fixture = current_pending(ArtifactPublicationPhaseV1::WitnessDurable, candidate);
    let next = advance(
        fixture.service.withdrawal_registry(),
        "unrelated",
        "advance",
    );
    fixture
        .service
        .install_withdrawal_frontier(next)
        .fixture("advance");
    let before = stored(fixture.directory.path());
    assert!(matches!(
        fixture
            .service
            .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 21),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::Capacity
        ))
    ));
    assert_eq!(stored(fixture.directory.path()), before);
    assert_eq!(
        fixture.service.recovery_required(),
        Some(&fixture.request.operation_id)
    );
    assert_eq!(
        fixture
            .service
            .acknowledged_publication_receipt(&fixture.request)
            .fixture("still no ACK"),
        None
    );
}
