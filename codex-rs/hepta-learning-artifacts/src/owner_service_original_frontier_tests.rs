use super::*;
use pretty_assertions::assert_eq;

fn next_withdrawal(config: &LearningArtifactOwnerServiceConfigV1) -> DatasetWithdrawalRegistry {
    let mut next = config.withdrawal_registry.clone();
    next.append(crate::DatasetWithdrawalNoticeV1 {
        notice_id: id("new-withdrawal"),
        dataset_digest: digest("withdrawn-dataset"),
        source_tombstone_digest: digest("source-tombstone"),
        authority_id: id("authority"),
        credential_chain_digest: digest("credential-chain"),
        signing_key_digest: digest("notice-signing-key"),
        authority_epoch: 1,
        issued_at: 20,
    })
    .fixture("append withdrawal notice");
    next
}

#[test]
fn owner_open_does_not_admit_a_withdrawal_prefix_rollback() {
    let root = artifact_test_dir();
    let mut config = configuration(&root);
    let base = config.clone();
    let next = next_withdrawal(&config);
    let mut owner =
        LearningArtifactOwnerService::open_with_original_withdrawal_floor(config.clone())
            .fixture("open");
    owner
        .install_withdrawal_frontier(next.clone())
        .fixture("advance");
    drop(owner);
    assert!(LearningArtifactOwnerService::open_with_original_withdrawal_floor(base).is_err());
    config.withdrawal_registry = next.clone();
    let reopened = LearningArtifactOwnerService::open_with_original_withdrawal_floor(config)
        .fixture("reopen with matching head");
    assert_eq!(
        reopened.withdrawal_registry().head_digest(),
        next.head_digest()
    );
}

#[test]
fn uncertain_withdrawal_persistence_fences_use_until_exact_reconciliation() {
    let root = artifact_test_dir();
    let config = configuration(&root);
    let next = next_withdrawal(&config);
    let mut owner =
        LearningArtifactOwnerService::open_with_original_withdrawal_floor(config).fixture("open");
    let request = publish_request(&owner);
    owner
        .publish(request.clone())
        .fixture("initial publication");
    let view = owner
        .current_registry_view(/*now*/ 20)
        .fixture("initial owner view");

    let floor = root.path().join("writer/withdrawal-floor-v1");
    #[cfg(unix)]
    let floor = {
        let mut records = fs::read_dir(&floor).fixture("actual per-record floor");
        let path = records
            .next()
            .fixture("original empty-frontier record")
            .fixture("record")
            .path();
        assert!(records.next().is_none());
        path
    };
    let original = fs::read(&floor).fixture("original floor");
    fs::write(&floor, b"incomplete floor").fixture("simulate torn storage");
    assert!(owner.install_withdrawal_frontier(next.clone()).is_err());
    assert_eq!(
        owner.withdrawal_registry().head_digest(),
        next.head_digest()
    );
    assert!(!owner.status(/*now*/ 20).ready);
    assert!(matches!(
        owner.current_registry_view(/*now*/ 20),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert!(matches!(
        owner.revalidate_current_registry_view(&view, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert!(matches!(
        owner.publish(request),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));

    fs::write(&floor, original).fixture("restore exact previous durable bytes");
    owner
        .install_withdrawal_frontier(next)
        .fixture("exact retry");
    assert!(owner.status(/*now*/ 20).ready);
    owner
        .revalidate_current_registry_view(&view, /*now*/ 20)
        .fixture("revalidate after the durable retry");
}
