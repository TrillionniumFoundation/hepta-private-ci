//! Actual publication files and owner calls after strict-signature reuse.
//! Withdrawal credentials below are explicit fixtures, not external consent.
use super::*;

use pretty_assertions::assert_eq;

use crate::DatasetWithdrawalNoticeV1;

fn persisted_head_path(directory: &TempDir, signed: &SignedCurrentArtifactHeadV1) -> PathBuf {
    directory.path().join("heads").join(format!(
        "{}-{}.head",
        signed.witness.generation.get(),
        Digest32::of_bytes(&signed.signing_bytes()),
    ))
}

#[test]
fn owner_signature_memo_warm_history_changes_and_cold_reopen_still_fail_closed() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let mut owner = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
    let first = publish_request(&owner);
    owner
        .publish(first.clone())
        .fixture("first actual publication");
    let mut second_manifest = manifest();
    second_manifest.artifact_id = id("second");
    second_manifest.generation = Generation::new(2).fixture("generation");
    second_manifest.predecessor_ids = vec![id("candidate")];
    let second = publish_manifest_request(
        &owner,
        second_manifest,
        id("second-operation"),
        Generation::new(2).fixture("registry generation"),
    );
    owner
        .publish(second.clone())
        .fixture("second actual publication");
    for _ in 0..2 {
        assert_eq!(
            owner
                .current_registry_view(20)
                .fixture("warm current")
                .receipt()
                .head_digest,
            second.signed_current_head.witness.head_digest,
        );
    }
    let path = persisted_head_path(&directory, &first.signed_current_head);
    let original = fs::read(&path).fixture("actual historical head");
    let permissions = fs::metadata(&path).fixture("head metadata").permissions();
    let mut corrupt_signature = original.clone();
    let index = corrupt_signature
        .iter()
        .rposition(|byte| *byte != b'\n')
        .fixture("signature byte");
    corrupt_signature[index] = if corrupt_signature[index] == b'0' {
        b'1'
    } else {
        b'0'
    };
    fs::write(&path, &corrupt_signature).fixture("corrupt historical signature");
    assert!(owner.current_registry_view(20).is_err());
    fs::write(&path, &original).fixture("restore exact head");
    owner
        .current_registry_view(20)
        .fixture("exact history restored");

    let changed_message = String::from_utf8(original.clone())
        .fixture("head UTF-8")
        .replacen(
            &first.signed_current_head.witness.head_digest.to_string(),
            &digest("changed-head-message").to_string(),
            1,
        );
    fs::write(&path, changed_message).fixture("change historical signed message");
    assert!(owner.current_registry_view(20).is_err());
    fs::write(&path, &original).fixture("restore signed message");
    owner
        .current_registry_view(20)
        .fixture("same valid history");
    fs::remove_file(&path).fixture("remove historical head");
    assert!(owner.current_registry_view(20).is_err());
    fs::write(&path, &original).fixture("restore deleted historical head");
    fs::set_permissions(&path, permissions).fixture("restore owner file permissions");

    config.required_current_head = Some(second.signed_current_head);
    drop(owner);
    let cold = LearningArtifactOwnerService::open(config).fixture("cold original owner");
    cold.current_registry_view(20).fixture("cold current read");
    fs::write(&path, &corrupt_signature).fixture("cold historical corruption");
    assert!(cold.current_registry_view(20).is_err());
}

#[test]
fn owner_signature_memo_preserves_current_signer_and_witness_time_checks() {
    for scenario in ["signer-expiry", "signer-revocation", "witness-expiry"] {
        let directory = artifact_test_dir();
        let mut config = configuration(&directory);
        let at = match scenario {
            "signer-expiry" => {
                config.trust.head_signers[0].expires_at = 50;
                51
            }
            "signer-revocation" => {
                config.trust.head_signers[0].revoked_at = Some(50);
                50
            }
            _ => 1_001,
        };
        let mut owner = LearningArtifactOwnerService::open(config).fixture("owner");
        let request = publish_request(&owner);
        owner.publish(request).fixture("actual signed publication");
        owner
            .current_registry_view(20)
            .fixture("warm live signature");
        owner.current_registry_view(20).fixture("warm repeat");
        assert!(owner.current_registry_view(at).is_err(), "{scenario}");
    }
}

#[test]
fn owner_signature_memo_preserves_writer_lease_expiry_before_new_prepared_state() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    config.writer_lease.expires_at = 50;
    config.writer_lease.signature = key().sign(&config.writer_lease.signing_bytes()).to_bytes();
    let mut owner = LearningArtifactOwnerService::open(config).fixture("owner");
    let first = publish_request(&owner);
    owner.publish(first).fixture("publish while lease is live");
    let mut second_manifest = manifest();
    second_manifest.artifact_id = id("second");
    second_manifest.generation = Generation::new(2).fixture("generation");
    second_manifest.predecessor_ids = vec![id("candidate")];
    let mut second = publish_manifest_request(
        &owner,
        second_manifest,
        id("expired-writer-operation"),
        Generation::new(2).fixture("registry generation"),
    );
    second.now = 51;
    assert!(owner.publish(second).is_err());
    assert_eq!(owner.registry().records().len(), 1);
    assert!(
        owner
            .host
            .recover_publication(&id("expired-writer-operation"))
            .fixture("no failed Prepared")
            .is_none()
    );
    owner
        .current_registry_view(51)
        .fixture("existing signed head still live");
}

#[test]
fn owner_signature_memo_does_not_cache_dataset_admission_across_frontier_or_restart() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let mut owner = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
    let request = publish_request(&owner);
    let ack = owner.publish(request.clone()).fixture("actual publication");
    let retained = owner
        .current_artifact_view_v2(&id("candidate"), 20)
        .fixture("live source");
    owner
        .current_artifact_view_v2(&id("candidate"), 20)
        .fixture("warm repeated use");
    let mut next = owner.withdrawal_registry().clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: id("fixture-withdrawal"),
        dataset_digest: digest("dataset"),
        source_tombstone_digest: digest("fixture-tombstone"),
        authority_id: id("fixture-source-owner"),
        credential_chain_digest: digest("fixture-source-credential"),
        signing_key_digest: digest("fixture-source-key"),
        authority_epoch: 1,
        issued_at: 21,
    })
    .fixture("explicit fixture withdrawal");
    owner
        .install_withdrawal_frontier(next)
        .fixture("owner frontier");
    assert!(
        owner
            .revalidate_current_artifact_view_v2(&retained, 21)
            .is_err()
    );
    assert!(
        owner
            .current_artifact_view_v2(&id("candidate"), 21)
            .is_err()
    );
    assert_eq!(
        owner
            .acknowledged_publication_receipt(&request)
            .fixture("historical ACK"),
        Some(ack.clone()),
    );
    config.withdrawal_registry = owner.withdrawal_registry().clone();
    config.required_current_head = Some(request.signed_current_head.clone());
    config.now = 21;
    drop(owner);
    let cold = LearningArtifactOwnerService::open(config).fixture("cold owner");
    assert!(cold.current_artifact_view_v2(&id("candidate"), 21).is_err());
    assert_eq!(
        cold.acknowledged_publication_receipt(&request)
            .fixture("cold historical ACK"),
        Some(ack),
    );
}
