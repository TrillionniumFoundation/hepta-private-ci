use super::*;

#[test]
fn durable_host_drain_allows_only_exact_pending_recovery_and_stays_draining() {
    let directory = TestDir::new();
    let bootstrap = bootstrap(&directory);
    let service = LearningArtifactOwnerService::open_durable(bootstrap.runtime.service.clone())
        .fixture("prepare owner");
    let publication = publish_request(&service);
    service
        .host
        .begin_publication(
            publication.operation_id.clone(),
            publication.admission.clone(),
            service.withdrawal_registry(),
            service.registry(),
            publication.expected_registry_predecessor_head,
            20,
        )
        .fixture("actual Prepared");
    drop(service);
    let clock = Arc::new(Clock(AtomicU64::new(20)));
    let host = LearningArtifactReferenceHostV1::open_with_clock(bootstrap.clone(), clock.clone())
        .fixture("reopen pending host");
    assert!(matches!(
        LearningArtifactOwnerService::open(bootstrap.runtime.service.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterFenceBusy
        ))
    ));
    let shutdown = host
        .handle(
            request(
                "drain-pending",
                ArtifactOwnerActionV1::Shutdown,
                Vec::new(),
                20,
                1,
            ),
            20,
        )
        .fixture("durable drain");
    assert!(!shutdown.should_shutdown);
    assert!(!host.shutdown_requested());
    assert!(directory.0.join("store/writer/DRAIN.v1").is_file());
    assert!(host.mark_stopped(20).is_err());
    let status = host.status(20, "pending durable stop").fixture("status");
    assert_eq!(status.phase, ArtifactOwnerRuntimePhaseV1::Draining);
    assert_eq!(
        status.recovery_operation_id,
        Some(publication.operation_id.clone())
    );
    let mut unrelated = publication.clone();
    unrelated.operation_id = id("unrelated");
    let denied = host
        .handle(
            request(
                "wrong-recovery",
                ArtifactOwnerActionV1::RecoverPublish,
                command_bytes(&unrelated),
                21,
                1,
            ),
            21,
        )
        .fixture("terminal denial");
    assert!(String::from_utf8_lossy(&denied.response).contains("recovery_operation_mismatch"));
    clock.0.store(25, Ordering::Release);
    let recovered = host
        .handle(
            request(
                "exact-recovery",
                ArtifactOwnerActionV1::RecoverPublish,
                command_bytes(&publication),
                25,
                1,
            ),
            25,
        )
        .fixture("exact recovery");
    assert!(String::from_utf8_lossy(&recovered.response).contains("publication.v1"));
    assert!(host.shutdown_requested());
    assert_eq!(
        host.status(25, "after recovery").fixture("status").phase,
        ArtifactOwnerRuntimePhaseV1::Draining
    );
    host.mark_stopped(25).fixture("only now stop is complete");
    drop(host);
    let mut reopen = bootstrap.runtime.service;
    reopen.now = 25;
    reopen.required_current_head = Some(publication.signed_current_head.clone());
    let mut compatibility =
        LearningArtifactOwnerService::open(reopen).fixture("ordinary entry honors durable state");
    assert!(compatibility.durable_drain_requested());
    assert!(compatibility.is_drained());
    assert!(matches!(
        compatibility.publish(publication.clone()),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert!(
        compatibility
            .acknowledged_publication_receipt(&publication)
            .fixture("read-only exact ACK")
            .is_some()
    );
}

#[test]
fn authenticated_backup_restores_the_same_published_owner_under_independent_config() {
    let directory = TestDir::new();
    let bootstrap = bootstrap(&directory);
    let preview = LearningArtifactOwnerService::open_durable(bootstrap.runtime.service.clone())
        .fixture("preview");
    let publication = publish_request(&preview);
    drop(preview);
    let host = LearningArtifactReferenceHostV1::open_with_clock(
        bootstrap.clone(),
        Arc::new(Clock(AtomicU64::new(20))),
    )
    .fixture("host");
    let published = host
        .handle(
            request(
                "publish-for-backup",
                ArtifactOwnerActionV1::Publish,
                command_bytes(&publication),
                20,
                1,
            ),
            20,
        )
        .fixture("real host publication");
    assert!(String::from_utf8_lossy(&published.response).contains("publication.v1"));
    let backed_up = host
        .handle(
            request("snapshot", ArtifactOwnerActionV1::Backup, Vec::new(), 21, 1),
            21,
        )
        .fixture("authenticated coherent backup");
    assert!(String::from_utf8_lossy(&backed_up.response).contains("backup.v1"));
    let backup = directory.0.join("backups/snapshot");
    let target = directory.0.join("restored");
    let receipt = restore_owner_root_v1(&backup, &target).fixture("restore complete exact files");
    assert_eq!(receipt.backup_id, id("snapshot"));
    assert!(!receipt.authority.grants_any());
    let mut config = bootstrap.runtime.service;
    config.root = target;
    config.now = 25;
    config.required_current_head = Some(publication.signed_current_head.clone());
    let restored = LearningArtifactOwnerService::open(config)
        .fixture("restored durable root via compatibility entry");
    assert_eq!(
        restored
            .current_registry_view(25)
            .fixture("same authenticated current view")
            .receipt()
            .head_digest,
        publication.signed_current_head.witness.head_digest
    );
    assert!(restored.withdrawal_frontier_is_durable());
    let manifest = backup.join("BACKUP.manifest");
    let mut bytes = fs::read(&manifest).fixture("retained manifest");
    bytes[0] ^= 1;
    fs::write(&manifest, bytes).fixture("corrupted manifest fixture");
    let invalid_target = directory.0.join("invalid-restore");
    assert!(restore_owner_root_v1(&backup, &invalid_target).is_err());
    assert!(!invalid_target.exists());
}

#[test]
fn bootstrap_and_command_decoders_reject_unknown_blank_and_crlf_fields() {
    let directory = TestDir::new();
    let service =
        LearningArtifactOwnerService::open(service_config(&directory)).fixture("preview owner");
    let bytes = command_bytes(&publish_request(&service));
    PublishArtifactCommandV1::decode(&bytes).fixture("positive canonical command");
    for suffix in ["unknown_field=1\n", "#comment\n", "\n"] {
        let mut altered = bytes.clone();
        altered.extend_from_slice(suffix.as_bytes());
        assert!(PublishArtifactCommandV1::decode(&altered).is_err());
    }
    let crlf = String::from_utf8(bytes)
        .fixture("fixture utf8")
        .replace('\n', "\r\n");
    assert!(PublishArtifactCommandV1::decode(crlf.as_bytes()).is_err());
    let signed = request(
        "canonical",
        ArtifactOwnerActionV1::Status,
        Vec::new(),
        20,
        1,
    );
    SignedArtifactOwnerRequestV1::decode(&signed.encode()).fixture("positive canonical request");
    let crlf = String::from_utf8(signed.encode())
        .fixture("wire utf8")
        .replace('\n', "\r\n");
    assert!(SignedArtifactOwnerRequestV1::decode(crlf.as_bytes()).is_err());
}

#[test]
fn complete_file_bootstrap_opens_the_same_host_and_invalid_inputs_create_no_owner() {
    use std::os::unix::fs::PermissionsExt;
    let directory = TestDir::new();
    let mut original = bootstrap(&directory);
    original.runtime.service.root = directory.0.join("configured-store");
    let valid = config_bytes(&original);
    let path = directory.0.join("config");
    fs::write(&path, &valid).fixture("complete actual config");
    fs::set_permissions(&path, fs::Permissions::from_mode(0o600)).fixture("private configuration");
    let loaded = ArtifactOwnerBootstrapV1::load(ArtifactOwnerBootstrapConfigV1 {
        config_path: path.clone(),
        now: 20,
    })
    .fixture("real full bootstrap parser");
    assert_eq!(loaded.runtime.service.root, original.runtime.service.root);
    let host = LearningArtifactReferenceHostV1::open_with_clock(
        loaded,
        Arc::new(Clock(AtomicU64::new(20))),
    )
    .fixture("host from file bootstrap");
    assert_eq!(
        host.status(20, "file configuration")
            .fixture("current actual status")
            .phase,
        ArtifactOwnerRuntimePhaseV1::Ready
    );
    drop(host);
    for (index, suffix) in [
        "unknown_field=1\n",
        "#comment\n",
        "\n",
        "listen=0.0.0.0:1\n",
    ]
    .iter()
    .enumerate()
    {
        let target = directory.0.join(format!("invalid-config-{index}"));
        let mut candidate = original.clone();
        candidate.runtime.service.root = target.clone();
        let mut bytes = config_bytes(&candidate);
        if suffix.starts_with("listen=") {
            bytes = String::from_utf8(bytes)
                .fixture("fixture config text")
                .replace("listen=127.0.0.1:0\n", suffix)
                .into_bytes();
        } else {
            bytes.extend_from_slice(suffix.as_bytes());
        }
        fs::write(&path, bytes).fixture("invalid config fixture");
        assert!(
            ArtifactOwnerBootstrapV1::load(ArtifactOwnerBootstrapConfigV1 {
                config_path: path.clone(),
                now: 20,
            })
            .is_err()
        );
        assert!(!target.exists(), "invalid config created owner state");
    }
}
