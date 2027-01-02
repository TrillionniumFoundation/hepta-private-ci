use super::*;
use crate::DatasetWithdrawalNoticeV1;
use crate::SignedDatasetWithdrawalFrontierV1;
use pretty_assertions::assert_eq;

fn published() -> (
    TempDir,
    LearningArtifactOwnerServiceConfigV1,
    LearningArtifactOwnerService,
) {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("original writer");
    let request = publish_request(&service);
    service.publish(request.clone()).fixture("real publication");
    config.required_current_head = Some(request.signed_current_head);
    drop(service);
    let service = LearningArtifactOwnerService::open(config.clone()).fixture("anchored owner");
    (directory, config, service)
}

fn next_registry(
    service: &LearningArtifactOwnerService,
    dataset: Digest32,
) -> DatasetWithdrawalRegistry {
    let mut next = service.withdrawal_registry().clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: id(&format!("withdrawal-{dataset}")),
        dataset_digest: dataset,
        source_tombstone_digest: digest("actual-tombstone"),
        authority_id: id("withdrawal-authority"),
        credential_chain_digest: digest("credential"),
        signing_key_digest: digest("notice-key"),
        authority_epoch: 1,
        issued_at: 20,
    })
    .fixture("original semantic registry append");
    next
}

fn signed(
    service: &LearningArtifactOwnerService,
    next: &DatasetWithdrawalRegistry,
) -> SignedDatasetWithdrawalFrontierV1 {
    let previous = service.signed_withdrawal_frontier_v1();
    let mut signed = SignedDatasetWithdrawalFrontierV1 {
        registry_id: service.trust.registry_id.clone(),
        withdrawal_scope_digest: next.scope_digest().fixture("scope"),
        storage_binding: service.storage_binding,
        statement_sequence: previous.map_or(1, |row| row.statement_sequence + 1),
        predecessor_statement_digest: previous.map_or(
            Digest32::ZERO,
            SignedDatasetWithdrawalFrontierV1::statement_digest,
        ),
        records: next.snapshot().records().len() as u64,
        withdrawal_head_digest: next.head_digest(),
        signer_id: id("owner-authority"),
        signing_key_digest: Digest32::of_bytes(&key().verifying_key().to_bytes()),
        authority_epoch: 1,
        issued_at: 20,
        signature: [0; 64],
    };
    signed.signature = key().sign(&signed.signing_bytes()).to_bytes();
    signed
}

fn row(directory: &TempDir, sequence: u64) -> PathBuf {
    directory
        .path()
        .join("writer/withdrawal-frontier-v1")
        .join(format!("{sequence:020}.frontier"))
}

#[test]
fn signed_frontier_survives_real_owner_reopen_and_blocks_old_descriptor_and_legacy_host() {
    let (directory, config, mut service) = published();
    let weak = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("old binding");
    let next = next_registry(&service, digest("dataset"));
    let signed = signed(&service, &next);
    service
        .install_signed_withdrawal_frontier_v1(next.clone(), signed.clone(), 20)
        .fixture("durable install");
    assert!(
        weak.with_current_with_clock(
            service.current_registry_view(20).fixture("CURRENT"),
            || Ok(20),
            |_| ()
        )
        .is_err()
    );
    assert!(matches!(
        service.install_withdrawal_frontier(next.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WithdrawalFrontierRequired
        ))
    ));
    let stored = fs::read(row(&directory, 1)).fixture("actual signed row");
    drop(service);
    assert!(matches!(
        LearningArtifactOwnerHost::open(
            &config.root,
            config.trust.clone(),
            config.writer_lease.clone(),
            20
        ),
        Err(ArtifactOwnerHostError::WithdrawalFrontierRequired)
    ));
    assert!(LearningArtifactOwnerService::open(config.clone()).is_err());
    let mut latest = config;
    latest.withdrawal_registry = next;
    let restored =
        LearningArtifactOwnerService::open(latest).fixture("latest full registry cold recovery");
    assert_eq!(restored.signed_withdrawal_frontier_v1(), Some(&signed));
    assert!(
        restored
            .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
            .is_err()
    );
    assert_eq!(
        fs::read(row(&directory, 1)).fixture("unchanged original row"),
        stored
    );
}

#[test]
fn exact_signed_retry_does_not_add_rows_and_invalid_authorization_does_not_activate_profile() {
    let (directory, _config, mut service) = published();
    let next = next_registry(&service, digest("unrelated"));
    let good = signed(&service, &next);
    for index in 0..4 {
        let mut bad = good.clone();
        match index {
            0 => bad.storage_binding = digest("other-storage"),
            1 => bad.withdrawal_scope_digest = digest("other-scope"),
            2 => bad.signature[0] ^= 1,
            3 => bad.records = 4_097,
            _ => unreachable!(),
        }
        assert!(
            service
                .install_signed_withdrawal_frontier_v1(next.clone(), bad, 20)
                .is_err()
        );
        assert!(!row(&directory, 1).parent().fixture("parent").exists());
        assert!(service.status(20).ready);
    }
    service
        .install_signed_withdrawal_frontier_v1(next.clone(), good.clone(), 20)
        .fixture("first ACK");
    let bytes = fs::read(row(&directory, 1)).fixture("row bytes");
    service
        .install_signed_withdrawal_frontier_v1(next, good, 21)
        .fixture("exact retry");
    assert_eq!(fs::read(row(&directory, 1)).fixture("row bytes"), bytes);
    assert_eq!(
        fs::read_dir(row(&directory, 1).parent().fixture("parent"))
            .fixture("row list")
            .count(),
        1
    );
}

#[test]
fn complete_fsynced_row_without_live_ack_cold_recovers_only_with_latest_complete_registry() {
    let (directory, config, service) = published();
    let next = next_registry(&service, digest("unrelated"));
    let signed = signed(&service, &next);
    service
        .host
        .verify_new_withdrawal_frontier(&signed, service.storage_binding, 20)
        .fixture("real authority");
    service
        .host
        .persist_withdrawal_frontier(service.withdrawal_registry(), None, &signed, 20)
        .fixture("original writer fsync before simulated lost ACK");
    assert_eq!(service.signed_withdrawal_frontier_v1(), None);
    let bytes = fs::read(row(&directory, 1)).fixture("durable row");
    drop(service);
    assert!(LearningArtifactOwnerService::open(config.clone()).is_err());
    let mut latest = config;
    latest.withdrawal_registry = next;
    let restored = LearningArtifactOwnerService::open(latest).fixture("cold exact recovery");
    assert_eq!(restored.signed_withdrawal_frontier_v1(), Some(&signed));
    let binding = restored
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("unrelated frontier");
    binding
        .with_current_with_clock(
            restored.current_registry_view(20).fixture("current"),
            || Ok(20),
            |_| (),
        )
        .fixture("real restored read");
    assert_eq!(fs::read(row(&directory, 1)).fixture("same row"), bytes);
}

#[test]
fn missing_first_truncated_or_oversized_rows_fail_closed_without_automatic_repair() {
    use std::os::unix::fs::PermissionsExt;
    for contents in [None, Some(vec![1, 2, 3]), Some(vec![0; 4_097])] {
        let directory = artifact_test_dir();
        let config = configuration(&directory);
        let service = LearningArtifactOwnerService::open(config.clone()).fixture("original store");
        drop(service);
        let target = row(&directory, 1);
        fs::create_dir(target.parent().fixture("profile directory")).fixture("partial create");
        fs::set_permissions(
            target.parent().fixture("profile directory"),
            fs::Permissions::from_mode(0o700),
        )
        .fixture("private mode");
        if let Some(bytes) = &contents {
            fs::write(&target, bytes).fixture("actual partial row");
            fs::set_permissions(&target, fs::Permissions::from_mode(0o600)).fixture("private row");
        }
        assert!(LearningArtifactOwnerService::open(config.clone()).is_err());
        assert!(matches!(
            LearningArtifactOwnerHost::open(
                &config.root,
                config.trust.clone(),
                config.writer_lease.clone(),
                20
            ),
            Err(ArtifactOwnerHostError::WithdrawalFrontierRequired)
        ));
        assert_eq!(fs::read(&target).ok(), contents);
    }
}

#[test]
fn failed_row_write_retains_old_frontier_and_fences_live_reads_and_further_installs() {
    let (directory, _config, mut service) = published();
    let next = next_registry(&service, digest("unrelated"));
    let first = signed(&service, &next);
    service
        .install_signed_withdrawal_frontier_v1(next, first.clone(), 20)
        .fixture("first durable frontier");
    let binding = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("live binding");
    let current = service
        .current_registry_view(20)
        .fixture("retained CURRENT");
    let next = next_registry(&service, digest("dataset"));
    let second = signed(&service, &next);
    fs::create_dir(row(&directory, 2)).fixture("real storage fault");
    assert!(
        service
            .install_signed_withdrawal_frontier_v1(next.clone(), second.clone(), 20)
            .is_err()
    );
    assert_eq!(service.signed_withdrawal_frontier_v1(), Some(&first));
    assert!(!service.status(20).ready);
    assert!(
        binding
            .with_current_with_clock(current, || Ok(20), |_| ())
            .is_err()
    );
    assert!(matches!(
        service.install_signed_withdrawal_frontier_v1(next, second, 20),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert!(row(&directory, 2).is_dir());
}

#[test]
fn retained_history_survives_signer_expiry_but_backdated_new_install_is_rejected() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    config.trust.head_signers[0].expires_at = 25;
    let mut service =
        LearningArtifactOwnerService::open(config.clone()).fixture("authorized owner at20");
    let original = service.withdrawal_registry().clone();
    let first = signed(&service, &original);
    service
        .install_signed_withdrawal_frontier_v1(original, first.clone(), 20)
        .fixture("signed before expiry");
    drop(service);
    config.now = 30;
    let mut service =
        LearningArtifactOwnerService::open(config).fixture("historical signature remains evidence");
    assert_eq!(service.signed_withdrawal_frontier_v1(), Some(&first));
    let next = next_registry(&service, digest("dataset"));
    let second = signed(&service, &next);
    assert_eq!(second.issued_at, 20);
    assert!(matches!(
        service.install_signed_withdrawal_frontier_v1(next, second, 30),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::SignerRevoked
        ))
    ));
    assert!(!row(&directory, 2).exists());
    assert!(service.status(30).ready);
}

#[test]
fn cold_recovery_checks_every_signature_prefix_and_exact_latest_registry() {
    let (directory, mut config, mut service) = published();
    let first_registry = next_registry(&service, digest("first"));
    let first = signed(&service, &first_registry);
    service
        .install_signed_withdrawal_frontier_v1(first_registry.clone(), first, 20)
        .fixture("first");
    let latest = next_registry(&service, digest("second"));
    let second = signed(&service, &latest);
    service
        .install_signed_withdrawal_frontier_v1(latest.clone(), second, 20)
        .fixture("second");
    let ahead = next_registry(&service, digest("third"));
    drop(service);
    for wrong in [first_registry, ahead] {
        config.withdrawal_registry = wrong;
        assert!(LearningArtifactOwnerService::open(config.clone()).is_err());
    }
    config.withdrawal_registry = latest;
    let restored =
        LearningArtifactOwnerService::open(config.clone()).fixture("full chain and exact registry");
    drop(restored);
    let mut bytes = fs::read(row(&directory, 1)).fixture("first row");
    let last = bytes.last_mut().fixture("signature byte");
    *last ^= 1;
    fs::write(row(&directory, 1), &bytes).fixture("real historical corruption");
    assert!(matches!(
        LearningArtifactOwnerService::open(config),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::InvalidSignature
        ))
    ));
    assert_eq!(
        fs::read(row(&directory, 1)).fixture("corruption preserved"),
        bytes
    );
}

#[cfg(target_os = "linux")]
#[test]
fn signed_frontier_updates_original_physical_read_view_and_survives_reopen() {
    let (directory, config, service) = published();
    drop(service);
    let mut service = LearningArtifactOwnerService::open_with_original_read_view(config.clone())
        .fixture("same owner with physical read view");
    let binding = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("live binding before withdrawal");
    let original_registry = service.registry().snapshot();
    let original_ack = service
        .read_original_publication(&id("operation"))
        .fixture("original physical ACK");
    let initial =
        fs::read(directory.path().join("withdrawal.CURRENT")).fixture("original physical frontier");

    let unrelated = next_registry(&service, digest("unrelated-dataset"));
    let first = signed(&service, &unrelated);
    service
        .install_signed_withdrawal_frontier_v1(unrelated.clone(), first, 20)
        .fixture("signed unrelated extension");
    service
        .host
        .require_original_withdrawal_frontier(&unrelated, config.storage_binding)
        .fixture("physical reader observes signed extension");
    assert_ne!(
        fs::read(directory.path().join("withdrawal.CURRENT")).fixture("advanced physical frontier"),
        initial
    );
    binding
        .with_current_with_clock(
            service.current_registry_view(20).fixture("actual current"),
            || Ok(20),
            |_| (),
        )
        .fixture("unrelated withdrawal preserves dataset eligibility");

    let revoked = next_registry(&service, digest("dataset"));
    let second = signed(&service, &revoked);
    service
        .install_signed_withdrawal_frontier_v1(revoked.clone(), second.clone(), 20)
        .fixture("signed dataset withdrawal");
    service
        .host
        .require_original_withdrawal_frontier(&revoked, config.storage_binding)
        .fixture("physical reader observes withdrawn dataset");
    assert!(
        binding
            .with_current_with_clock(
                service
                    .current_registry_view(20)
                    .fixture("unchanged current"),
                || Ok(20),
                |_| (),
            )
            .is_err()
    );
    assert_eq!(service.registry().snapshot(), original_registry);
    assert_eq!(
        service
            .read_original_publication(&id("operation"))
            .fixture("historical ACK remains exact"),
        original_ack
    );
    let physical = fs::read(directory.path().join("withdrawal.CURRENT"))
        .fixture("complete latest physical frontier");
    drop(service);

    assert!(LearningArtifactOwnerService::open_with_original_read_view(config.clone()).is_err());
    let mut latest = config;
    latest.withdrawal_registry = revoked;
    let reopened = LearningArtifactOwnerService::open_with_original_read_view(latest)
        .fixture("latest signed and physical frontier reopen");
    assert_eq!(reopened.signed_withdrawal_frontier_v1(), Some(&second));
    assert_eq!(
        fs::read(directory.path().join("withdrawal.CURRENT"))
            .fixture("unchanged physical frontier"),
        physical
    );
    assert_eq!(
        reopened
            .read_original_publication(&id("operation"))
            .fixture("reopened original ACK"),
        original_ack
    );
}
