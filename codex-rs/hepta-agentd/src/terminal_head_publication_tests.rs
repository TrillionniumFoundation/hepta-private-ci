use codex_hepta_learning_artifacts::DatasetWithdrawalNoticeV1;
use codex_hepta_types::FixedQ32;
use std::assert_eq;

use super::*;

#[path = "terminal_head_publication_test_support.rs"]
mod support;
use support::*;

#[test]
fn signed_feedback_head_is_published_reopened_decoded_and_evaluated() {
    let fixture = Fixture::new(&[FixedQ32::ONE, FixedQ32::from_raw(3 << 32)]);
    let candidate = prepared(&fixture);
    let now = owners::now_ms().expect("clock");
    let root = fixture.root.path().join("head-artifacts");
    let mut config = configuration(&root, now);
    let mut owner = LearningArtifactOwnerService::open(config.clone()).expect("artifact owner");
    let request = request(&owner, &candidate, now, |_| {});
    let publication = PreparedTerminalHeadPublicationV1::prepare(
        candidate.clone(),
        code_digest(),
        request.clone(),
    )
    .expect("exact binding");
    assert_eq!(
        publication.acknowledged_receipt(&owner).expect("unseen"),
        None
    );
    let published = publication
        .publish(&mut owner, &fixture.ledger, now)
        .expect("actual durable publication");
    let receipt = published.receipt().clone();
    config.required_current_head = Some(request.signed_current_head.clone());
    drop(owner);
    let reopened = LearningArtifactOwnerService::open(config).expect("reopened artifact owner");
    let retry =
        PreparedTerminalHeadPublicationV1::prepare(candidate.clone(), code_digest(), request)
            .expect("same request");
    assert_eq!(
        retry.acknowledged_receipt(&reopened).expect("durable ACK"),
        Some(receipt.clone())
    );
    let (snapshot, payload) = files(&root, &candidate, &receipt);
    let mut loaded = published
        .load(&reopened, &fixture.ledger, snapshot, payload, now)
        .expect("cold actual bytes");
    let features = batch(candidate.head());
    let output = loaded
        .evaluate(&reopened, &fixture.ledger, &features, now)
        .expect("current-owner evaluation");
    assert_eq!(
        output,
        candidate
            .head()
            .evaluate(&features)
            .expect("direct numerical reference")
    );
    assert_eq!(output.action_logits_q24[1], 2 << 24);
    assert_eq!(
        fixture.definition.runtime.head_digest,
        fixture.head.head_digest()
    );
    assert_ne!(fixture.definition.runtime.head_digest, output.head_digest);
    loaded.close();
    assert!(
        loaded
            .evaluate(&reopened, &fixture.ledger, &features, now)
            .is_err()
    );
}

#[test]
fn structurally_valid_manifest_substitutions_are_rejected_before_publication() {
    let fixture = Fixture::new(&[FixedQ32::ONE]);
    let candidate = prepared(&fixture);
    let now = owners::now_ms().expect("clock");
    let root = fixture.root.path().join("head-artifacts");
    let owner = LearningArtifactOwnerService::open(configuration(&root, now)).expect("owner");
    for field in 0..13 {
        let request = request(&owner, &candidate, now, |manifest| match field {
            0 => manifest.runtime_tuple_digest = digest("other-runtime"),
            1 => manifest.device_profile_digest = digest("other-device"),
            2 => manifest.normalization_digest = digest("other-normalization"),
            3 => manifest.training_code_digest = digest("other-code"),
            4 => manifest.schema_profile_digest = digest("other-schema"),
            5 => manifest.compatibility_digest = digest("other-credit"),
            6 => manifest.objective_class_digest = digest("other-objective"),
            7 => manifest.source_dataset_digests = vec![digest("other-dataset")],
            8 => manifest.artifact_id = id("other-artifact"),
            9 => manifest.producer_id = id("other-producer"),
            10 => manifest.kind = ArtifactKind::Model,
            11 => manifest
                .lineage_digests
                .retain(|d| *d != candidate.original_definition_digest()),
            _ => manifest
                .lineage_digests
                .retain(|d| *d != candidate.rows_digest()),
        });
        assert!(
            PreparedTerminalHeadPublicationV1::prepare(candidate.clone(), code_digest(), request)
                .is_err(),
            "field {field}"
        );
    }
    let mut changed = request(&owner, &candidate, now, |_| {});
    changed.payload.push(0);
    assert!(PreparedTerminalHeadPublicationV1::prepare(candidate, code_digest(), changed).is_err());
    assert!(owner.registry().records().is_empty());
}

#[test]
fn actual_signed_source_correction_blocks_publication() {
    let mut fixture = Fixture::new(&[FixedQ32::ONE]);
    let candidate = prepared(&fixture);
    let now = owners::now_ms().expect("clock");
    let root = fixture.root.path().join("head-artifacts");
    let mut owner = LearningArtifactOwnerService::open(configuration(&root, now)).expect("owner");
    let request = request(&owner, &candidate, now, |_| {});
    let publication = PreparedTerminalHeadPublicationV1::prepare(candidate, code_digest(), request)
        .expect("prepared");
    correct_source(&mut fixture, now);
    assert!(matches!(
        publication.publish(&mut owner, &fixture.ledger, now),
        Err(TerminalHeadPublicationErrorV1::Source(_))
    ));
    assert!(owner.registry().records().is_empty());
}

#[test]
fn correction_after_loading_closes_consumer_and_preserves_historical_ack() {
    let mut fixture = Fixture::new(&[FixedQ32::ONE]);
    let candidate = prepared(&fixture);
    let now = owners::now_ms().expect("clock");
    let root = fixture.root.path().join("head-artifacts");
    let mut owner = LearningArtifactOwnerService::open(configuration(&root, now)).expect("owner");
    let request = request(&owner, &candidate, now, |_| {});
    let published = PreparedTerminalHeadPublicationV1::prepare(
        candidate.clone(),
        code_digest(),
        request.clone(),
    )
    .expect("prepared")
    .publish(&mut owner, &fixture.ledger, now)
    .expect("publish");
    let receipt = published.receipt().clone();
    let (snapshot, payload) = files(&root, &candidate, &receipt);
    let mut loaded = published
        .load(&owner, &fixture.ledger, snapshot, payload, now)
        .expect("load");
    let features = batch(candidate.head());
    assert!(
        loaded
            .evaluate(&owner, &fixture.ledger, &features, now)
            .is_ok()
    );
    correct_source(&mut fixture, owners::now_ms().expect("current clock"));
    assert!(matches!(
        loaded.evaluate(&owner, &fixture.ledger, &features, now),
        Err(TerminalHeadPublicationErrorV1::Source(_))
    ));
    assert!(matches!(
        loaded.evaluate(&owner, &fixture.ledger, &features, now),
        Err(TerminalHeadPublicationErrorV1::Pin(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert_eq!(
        owner
            .acknowledged_publication_receipt(&request)
            .expect("historical ACK"),
        Some(receipt)
    );
}

#[test]
fn host_installed_dataset_withdrawal_blocks_loaded_head_use() {
    let fixture = Fixture::new(&[FixedQ32::ONE]);
    let candidate = prepared(&fixture);
    let now = owners::now_ms().expect("clock");
    let root = fixture.root.path().join("head-artifacts");
    let mut owner = LearningArtifactOwnerService::open(configuration(&root, now)).expect("owner");
    let request = request(&owner, &candidate, now, |_| {});
    let published = PreparedTerminalHeadPublicationV1::prepare(
        candidate.clone(),
        code_digest(),
        request.clone(),
    )
    .expect("prepared")
    .publish(&mut owner, &fixture.ledger, now)
    .expect("publish");
    let receipt = published.receipt().clone();
    let (snapshot, payload) = files(&root, &candidate, &receipt);
    let mut loaded = published
        .load(&owner, &fixture.ledger, snapshot, payload, now)
        .expect("load");
    let mut frontier = owner.withdrawal_registry().clone();
    frontier
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("withdraw-trained-source"),
            dataset_digest: candidate.candidate().dataset_digest,
            source_tombstone_digest: digest("host-tombstone"),
            authority_id: id("native-dataset-authority"),
            credential_chain_digest: digest("test-host-authenticated-chain"),
            signing_key_digest: digest("test-host-authenticated-key"),
            authority_epoch: 1,
            issued_at: now,
        })
        .expect("host withdrawal event");
    owner
        .install_withdrawal_frontier(frontier)
        .expect("monotonic host frontier");
    assert!(matches!(
        loaded.evaluate(&owner, &fixture.ledger, &batch(candidate.head()), now),
        Err(TerminalHeadPublicationErrorV1::Binding("withdrawn dataset"))
    ));
    assert_eq!(
        owner
            .acknowledged_publication_receipt(&request)
            .expect("historical ACK"),
        Some(receipt)
    );
}

#[test]
fn malformed_signed_head_and_tampered_durable_payload_are_rejected() {
    let fixture = Fixture::new(&[FixedQ32::ONE]);
    let candidate = prepared(&fixture);
    let now = owners::now_ms().expect("clock");
    let root = fixture.root.path().join("head-artifacts");
    let mut owner = LearningArtifactOwnerService::open(configuration(&root, now)).expect("owner");
    let valid = request(&owner, &candidate, now, |_| {});
    let mut bad = valid.clone();
    bad.signed_current_head.signature[0] ^= 1;
    let publication =
        PreparedTerminalHeadPublicationV1::prepare(candidate.clone(), code_digest(), bad)
            .expect("content binding");
    assert!(
        publication
            .publish(&mut owner, &fixture.ledger, now)
            .is_err()
    );
    assert!(owner.registry().records().is_empty());
    let published =
        PreparedTerminalHeadPublicationV1::prepare(candidate.clone(), code_digest(), valid)
            .expect("prepared")
            .publish(&mut owner, &fixture.ledger, now)
            .expect("publish");
    let receipt = published.receipt().clone();
    let path = root.join("payloads").join(format!(
        "{}-{}.bin",
        candidate.artifact_id(),
        candidate.head().head_digest()
    ));
    let mut bytes = std::fs::read(&path).expect("durable bytes");
    let index = bytes.len() - 1;
    bytes[index] ^= 1;
    std::fs::write(path, bytes).expect("controlled corruption");
    let (snapshot, payload) = files(&root, &candidate, &receipt);
    assert!(
        published
            .load(&owner, &fixture.ledger, snapshot, payload, now)
            .is_err()
    );
}
