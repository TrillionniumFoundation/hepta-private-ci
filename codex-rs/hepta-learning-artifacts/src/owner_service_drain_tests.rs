//! Current owner-service drain and durable-control contracts.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn drain_rejects_new_publication_without_creating_prepared() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("open service");
    let request = publish_request(&service);
    let head = service.registry().snapshot().head_digest;
    assert!(!service.is_drained());
    service.begin_drain();
    service.begin_drain();
    assert!(service.is_drained());
    assert!(matches!(
        service.publish(request.clone()),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert!(
        service
            .host
            .recover_publication(&request.operation_id)
            .fixture("no new checkpoint")
            .is_none()
    );
    assert_eq!(service.registry().snapshot().head_digest, head);
    assert!(service.is_drained());
}

#[test]
fn drain_serves_exact_terminal_receipt_without_reopening_admission() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("open service");
    let request = publish_request(&service);
    let receipt = service.publish(request.clone()).fixture("publish");
    service.begin_drain();
    assert_eq!(
        service
            .acknowledged_publication_receipt(&request)
            .fixture("historical receipt")
            .fixture("acknowledged receipt"),
        receipt
    );
    let mut altered = request.clone();
    altered.payload[0] ^= 1;
    assert!(service.acknowledged_publication_receipt(&altered).is_err());
    assert!(service.publish(altered).is_err());
    let mut unrelated = request;
    unrelated.operation_id = id("unrelated");
    assert!(matches!(
        service.publish(unrelated),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert!(service.is_drained());
    assert_eq!(
        service.registry().snapshot().head_digest,
        receipt.registry_head_digest
    );
}

#[test]
fn corrupt_checkpoint_never_becomes_drained() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("open service");
    let request = publish_request(&service);
    service
        .host
        .begin_publication(
            request.operation_id.clone(),
            request.admission.clone(),
            service.withdrawal_registry(),
            service.registry(),
            request.expected_registry_predecessor_head,
            request.now,
        )
        .fixture("create the current checkpoint before corrupting it");
    let path = fs::read_dir(directory.path().join("transactions"))
        .fixture("read current checkpoint directory")
        .next()
        .fixture("checkpoint exists")
        .fixture("checkpoint entry")
        .path();
    fs::write(path, b"truncated").fixture("inject uncertain checkpoint");
    assert!(service.publish(request.clone()).is_err());
    service.begin_drain();
    assert!(!service.is_drained());
    assert!(service.publish(request).is_err());
    assert!(!service.is_drained());
    assert!(matches!(
        service.current_registry_view(20),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(_))
    ));
}

#[cfg(unix)]
#[test]
fn durable_drain_survives_restart_and_remains_idempotent() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("open service");
    let request = publish_request(&service);
    service.begin_drain_durable().fixture("durable stop");
    let path = directory.path().join("writer/DRAIN.v1");
    let original = fs::read(&path).fixture("read stop");
    service.begin_drain_durable().fixture("exact stop retry");
    assert_eq!(fs::read(&path).fixture("read retry"), original);
    drop(service);
    let mut service = LearningArtifactOwnerService::open(configuration(&directory))
        .fixture("reopen stopped service");
    assert!(service.durable_drain_requested());
    assert!(service.is_drained());
    assert!(matches!(
        service.publish(request.clone()),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert!(
        service
            .host
            .recover_publication(&request.operation_id)
            .fixture("no Prepared")
            .is_none()
    );
}

#[cfg(unix)]
#[test]
fn every_truncated_drain_record_rejects_startup() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("open service");
    service.begin_drain_durable().fixture("durable stop");
    drop(service);
    let path = directory.path().join("writer/DRAIN.v1");
    let bytes = fs::read(&path).fixture("read stop");
    for end in 0..bytes.len() {
        fs::write(&path, &bytes[..end]).fixture("truncate stop");
        assert!(
            LearningArtifactOwnerService::open(configuration(&directory)).is_err(),
            "truncation at {end} reopened admission"
        );
    }
    fs::write(&path, &bytes).fixture("restore exact test fixture");
    let mut foreign = configuration(&directory);
    foreign.storage_binding = digest("another binding");
    assert!(LearningArtifactOwnerService::open(foreign).is_err());
    let service = LearningArtifactOwnerService::open(configuration(&directory))
        .fixture("reopen canonical stop");
    assert!(service.is_drained());
}

#[cfg(unix)]
#[test]
fn failed_durable_stop_never_acknowledges_drain_or_reopens_admission() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("open service");
    let request = publish_request(&service);
    fs::create_dir(directory.path().join("writer/DRAIN.v1")).fixture("inject invalid record type");
    assert!(service.begin_drain_durable().is_err());
    assert!(!service.durable_drain_requested());
    assert!(!service.is_drained());
    assert!(matches!(
        service.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    service.begin_drain();
    assert!(!service.is_drained());
    drop(service);
    assert!(LearningArtifactOwnerService::open(configuration(&directory)).is_err());
}

#[test]
fn wrong_signed_head_is_rejected_before_prepared() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("open service");
    let mut request = publish_request(&service);
    request.signed_current_head.witness.head_digest = digest("wrong proposed registry");
    request.signed_current_head.signature = key()
        .sign(&request.signed_current_head.signing_bytes())
        .to_bytes();
    assert!(service.publish(request.clone()).is_err());
    assert!(
        service
            .host
            .recover_publication(&request.operation_id)
            .fixture("no Prepared for rejected head")
            .is_none()
    );
    assert!(service.recovery_required().is_none());
}

#[test]
fn recovered_payload_is_reopened_before_publication_advances() {
    let directory = artifact_test_dir();
    let service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("open service");
    let request = publish_request(&service);
    let mut transaction = service
        .host
        .begin_publication(
            request.operation_id.clone(),
            request.admission.clone(),
            service.withdrawal_registry(),
            service.registry(),
            request.expected_registry_predecessor_head,
            request.now,
        )
        .fixture("prepare");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&transaction, &mut staged, 20)
        .fixture("stage");
    let path = service
        .host
        .ensure_payload_durable(&mut transaction, &staged, &request.payload, 20)
        .fixture("payload phase");
    drop(service);
    fs::write(directory.path().join(path), b"damaged").fixture("inject post-checkpoint corruption");
    let mut service = LearningArtifactOwnerService::open(configuration(&directory))
        .fixture("recover pending publication");
    assert!(service.publish(request.clone()).is_err());
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
    assert_eq!(
        service
            .host
            .recover_publication(&request.operation_id)
            .fixture("checkpoint")
            .fixture("present")
            .checkpoint
            .phase,
        ArtifactPublicationPhaseV1::PayloadDurable
    );
    service.begin_drain();
    assert!(!service.is_drained());
}

#[cfg(unix)]
#[test]
fn durable_stop_survives_sigkill() {
    use std::process::Child;
    use std::process::Command;
    use std::time::Duration;
    use std::time::Instant;

    const CHILD_ROOT: &str = "HEPTA_ARTIFACT_R3_STOP_CHILD_ROOT";
    if let Some(root) = std::env::var_os(CHILD_ROOT) {
        let root = PathBuf::from(root);
        // Reuse the current authenticated fixture; only its owned store root
        // comes from the parent. The temporary fixture is dropped immediately.
        let mut child_config = configuration(&artifact_test_dir());
        child_config.root = root.clone();
        let mut service = LearningArtifactOwnerService::open(child_config).fixture("child open");
        service.begin_drain_durable().fixture("child durable stop");
        fs::write(root.join("child-ready"), b"durable").fixture("child ready");
        loop {
            std::thread::sleep(Duration::from_millis(/*millis*/ 50));
        }
    }

    struct ChildGuard(Child);
    impl Drop for ChildGuard {
        fn drop(&mut self) {
            let _ = self.0.kill();
            let _ = self.0.wait();
        }
    }
    let directory = artifact_test_dir();
    let mut child = ChildGuard(
        Command::new(std::env::current_exe().fixture("test executable"))
            .arg("--exact")
            .arg("owner_service::tests::drain::durable_stop_survives_sigkill")
            .arg("--nocapture")
            .env(CHILD_ROOT, directory.path())
            .spawn()
            .fixture("spawn real writer child"),
    );
    let started = Instant::now();
    while !directory.path().join("child-ready").exists() {
        assert!(
            child.0.try_wait().fixture("child status").is_none(),
            "child exited before stop"
        );
        assert!(
            started.elapsed() < Duration::from_secs(/*secs*/ 15),
            "child readiness timeout"
        );
        std::thread::sleep(Duration::from_millis(/*millis*/ 10));
    }
    assert!(LearningArtifactOwnerService::open(configuration(&directory)).is_err());
    child.0.kill().fixture("kill writer without destructors");
    assert!(!child.0.wait().fixture("observe exit").success());
    let mut service = LearningArtifactOwnerService::open(configuration(&directory))
        .fixture("reopen after killed writer");
    assert!(service.durable_drain_requested());
    assert!(service.is_drained());
    let request = publish_request(&service);
    assert!(matches!(
        service.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
}

#[test]
fn legacy_open_without_floor_keeps_compatibility_without_creating_one() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("legacy open");
    let floor = directory.path().join("writer/withdrawal-floor-v1");
    assert!(!service.withdrawal_frontier_is_durable());
    assert!(!floor.exists());
    service
        .install_withdrawal_frontier(config.withdrawal_registry.clone())
        .fixture("compatible unchanged frontier");
    assert!(!service.withdrawal_frontier_is_durable());
    assert!(!floor.exists());
    drop(service);
    let reopened = LearningArtifactOwnerService::open(config).fixture("legacy reopen");
    assert!(!reopened.withdrawal_frontier_is_durable());
    assert!(!floor.exists());
}

#[cfg(unix)]
#[test]
fn legacy_open_revalidates_an_existing_durable_withdrawal_floor() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open_with_durable_withdrawals(config.clone())
        .fixture("explicit durable mode");
    assert!(service.withdrawal_frontier_is_durable());
    let mut newer = config.withdrawal_registry.clone();
    newer
        .append(crate::DatasetWithdrawalNoticeV1 {
            notice_id: id("notice"),
            dataset_digest: digest("dataset"),
            source_tombstone_digest: digest("tombstone"),
            authority_id: id("dataset-authority"),
            credential_chain_digest: digest("credential"),
            signing_key_digest: digest("withdrawal-key"),
            authority_epoch: 1,
            issued_at: 10,
        })
        .fixture("authenticated fixture frontier");
    service
        .install_withdrawal_frontier(newer.clone())
        .fixture("persist new floor");
    let floor = directory.path().join("writer/withdrawal-floor-v1");
    let before = durable_files(&floor);
    drop(service);
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::InvalidData
    ));
    assert_eq!(durable_files(&floor), before);
    let mut latest = config;
    latest.withdrawal_registry = newer.clone();
    let reopened = LearningArtifactOwnerService::open(latest).fixture("legacy open honors floor");
    assert!(reopened.withdrawal_frontier_is_durable());
    assert_eq!(
        reopened.withdrawal_registry().head_digest(),
        newer.head_digest()
    );
    assert_eq!(durable_files(&floor), before);
}

#[cfg(unix)]
#[test]
fn pending_publication_durable_stop_keeps_recovery_and_writer_fence() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let service = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
    let request = publish_request(&service);
    service
        .host
        .begin_publication(
            request.operation_id.clone(),
            request.admission.clone(),
            service.withdrawal_registry(),
            service.registry(),
            request.expected_registry_predecessor_head,
            request.now,
        )
        .fixture("durable pending transaction");
    drop(service);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("pending owner");
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
    let transactions = directory.path().join("transactions");
    let pending_bytes = durable_files(&transactions);
    service.begin_drain_durable().fixture("persist stop intent");
    assert!(service.durable_drain_requested());
    assert!(!service.is_drained());
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
    assert!(matches!(
        service.publish(request.clone()),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert_eq!(
        service
            .acknowledged_publication_receipt(&request)
            .fixture("still no ACK"),
        None
    );
    assert_eq!(durable_files(&transactions), pending_bytes);
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterFenceBusy
        ))
    ));
    drop(service);
    let reopened =
        LearningArtifactOwnerService::open(config).fixture("reopen stopped pending owner");
    assert!(reopened.durable_drain_requested());
    assert!(!reopened.is_drained());
    assert_eq!(reopened.recovery_required(), Some(&request.operation_id));
    assert_eq!(durable_files(&transactions), pending_bytes);
    assert_eq!(
        reopened
            .host
            .recover_publication(&request.operation_id)
            .fixture("read checkpoint")
            .fixture("pending checkpoint")
            .checkpoint
            .phase,
        ArtifactPublicationPhaseV1::Prepared
    );
}

#[cfg(unix)]
#[test]
fn durable_stop_ack_lookup_is_readonly_after_expiry() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let mut request = publish_request(&service);
    let receipt = service
        .publish(request.clone())
        .fixture("publish before stop");
    service.begin_drain_durable().fixture("durable stop");
    request.now = 2_000;
    let status = service.status(request.now);
    let before = durable_files(directory.path());
    assert_eq!(
        service
            .acknowledged_publication_receipt(&request)
            .fixture("historical ACK"),
        Some(receipt)
    );
    assert_eq!(service.status(request.now), status);
    assert_eq!(durable_files(directory.path()), before);
    assert!(service.is_drained());
    assert!(matches!(
        service.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
}

#[cfg(not(unix))]
#[test]
fn explicit_durable_withdrawals_reject_before_creating_store_on_unsupported_platform() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    config.root = directory.path().join("absent-owner");
    let root = config.root.clone();
    assert!(!root.exists());
    assert!(
        matches!(LearningArtifactOwnerService::open_with_durable_withdrawals(config),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::Unsupported)
    );
    assert!(!root.exists());
}

#[cfg(unix)]
enum UnsafeDrainRecord {
    Symlink,
    HardLink,
    SharedPermissions,
}

#[cfg(unix)]
fn assert_service_rejects_unsafe_drain_record(mutation: UnsafeDrainRecord) {
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::fs::symlink;

    let directory = artifact_test_dir();
    let outside = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("open service");
    let request = publish_request(&service);
    service
        .begin_drain_durable()
        .fixture("persist private stop");
    assert!(service.durable_drain_requested());
    let path = directory.path().join("writer/DRAIN.v1");
    let external = outside.path().join("DRAIN.v1");
    let original = fs::read(&path).fixture("read private stop");
    match mutation {
        UnsafeDrainRecord::Symlink => {
            fs::rename(&path, &external).fixture("move stop outside owner root");
            symlink(&external, &path).fixture("substitute symlink");
        }
        UnsafeDrainRecord::HardLink => {
            fs::hard_link(&path, &external).fixture("create alias outside owner root");
        }
        UnsafeDrainRecord::SharedPermissions => {
            fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o640))
                .fixture("make stop readable outside owner");
        }
    }

    assert!(matches!(
        service.begin_drain_durable(),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::InvalidData
    ));
    assert!(!service.durable_drain_requested());
    assert!(!service.is_drained());
    assert!(service.status(config.now).draining);
    assert!(!service.status(config.now).ready);
    assert!(matches!(
        service.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert_eq!(fs::read(&path).fixture("unchanged rejected stop"), original);
    drop(service);

    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::InvalidData
    ));
    assert_eq!(
        fs::read(&path).fixture("unchanged rejected reopen"),
        original
    );
    match mutation {
        UnsafeDrainRecord::Symlink => {
            fs::remove_file(&path).fixture("remove substituted link");
            fs::rename(&external, &path).fixture("restore private stop");
        }
        UnsafeDrainRecord::HardLink => {
            fs::remove_file(&external).fixture("remove external hard link");
        }
        UnsafeDrainRecord::SharedPermissions => {
            fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o600))
                .fixture("restore private permissions");
        }
    }
    let service = LearningArtifactOwnerService::open(config).fixture("reconcile private stop");
    assert!(service.durable_drain_requested());
    assert!(service.is_drained());
    assert_eq!(
        fs::read(path).fixture("unchanged reconciled stop"),
        original
    );
}

#[cfg(unix)]
#[test]
fn durable_drain_service_rejects_symlink_on_retry_and_reopen() {
    assert_service_rejects_unsafe_drain_record(UnsafeDrainRecord::Symlink);
}

#[cfg(unix)]
#[test]
fn durable_drain_service_rejects_hard_link_on_retry_and_reopen() {
    assert_service_rejects_unsafe_drain_record(UnsafeDrainRecord::HardLink);
}

#[cfg(unix)]
#[test]
fn durable_drain_service_rejects_shared_permissions_on_retry_and_reopen() {
    assert_service_rejects_unsafe_drain_record(UnsafeDrainRecord::SharedPermissions);
}

#[cfg(unix)]
#[test]
fn durable_drain_service_rejects_symlinked_writer_directory() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("open service");
    let request = publish_request(&service);
    service.begin_drain_durable().fixture("persist stop");
    let writer = directory.path().join("writer");
    let moved_writer = directory.path().join("moved-writer");
    let original = fs::read(writer.join("DRAIN.v1")).fixture("read stop");
    fs::rename(&writer, &moved_writer).fixture("move writer directory");
    std::os::unix::fs::symlink(&moved_writer, &writer).fixture("substitute writer symlink");

    assert!(matches!(
        service.begin_drain_durable(),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::InvalidData
    ));
    assert!(!service.durable_drain_requested());
    assert!(!service.is_drained());
    assert!(matches!(
        service.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    drop(service);
    // Startup rejects the parent while opening the host, before controls run.
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::PathBoundary
        ))
    ));
    assert_eq!(
        fs::read(moved_writer.join("DRAIN.v1")).fixture("unchanged stop outside writer path"),
        original
    );
    fs::remove_file(&writer).fixture("remove writer symlink");
    fs::rename(&moved_writer, &writer).fixture("restore writer directory");
    let service = LearningArtifactOwnerService::open(config).fixture("reconcile restored writer");
    assert!(service.durable_drain_requested());
    assert!(service.is_drained());
}

#[cfg(unix)]
#[test]
fn durable_drain_service_preserves_uncertainty_while_record_is_locked() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("open service");
    service.begin_drain_durable().fixture("persist stop");
    let path = directory.path().join("writer/DRAIN.v1");
    let original = fs::read(&path).fixture("read stop");
    let locked = fs::File::open(&path).fixture("open stop for exclusive lock");
    locked.try_lock().fixture("lock stop against validation");
    assert!(matches!(
        service.begin_drain_durable(),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::WouldBlock
    ));
    assert!(!service.durable_drain_requested());
    assert!(!service.is_drained());
    assert!(service.status(config.now).draining);
    assert!(!service.status(config.now).ready);
    drop(service);
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::WouldBlock
    ));
    locked.unlock().fixture("allow stop reconciliation");
    let service = LearningArtifactOwnerService::open(config).fixture("reconcile unlocked stop");
    assert!(service.durable_drain_requested());
    assert!(service.is_drained());
    assert_eq!(fs::read(path).fixture("unchanged unlocked stop"), original);
}

#[cfg(not(unix))]
#[test]
fn durable_drain_service_preserves_unsupported_write_and_reopen() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("open service");
    let request = publish_request(&service);
    let path = directory.path().join("writer/DRAIN.v1");
    assert!(matches!(
        service.begin_drain_durable(),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::Unsupported
    ));
    assert!(!path.exists());
    assert!(!service.durable_drain_requested());
    assert!(!service.is_drained());
    assert!(matches!(
        service.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    drop(service);

    let registry = &config.trust.registry_id;
    let scope = config.trust.withdrawal_scope_digest;
    let binding = config.storage_binding;
    let record = format!("HEPTA-ARTIFACT-DRAIN-V1\n{registry}\n{scope}\n{binding}\n");
    fs::write(&path, &record).fixture("supply exact existing stop");
    assert!(matches!(
        LearningArtifactOwnerService::open(config),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::Unsupported
    ));
    assert_eq!(
        fs::read(path).fixture("unchanged unsupported stop"),
        record.as_bytes()
    );
}

#[cfg(unix)]
fn durable_files(root: &std::path::Path) -> std::collections::BTreeMap<PathBuf, Vec<u8>> {
    let mut directories = vec![root.to_owned()];
    let mut files = std::collections::BTreeMap::new();
    while let Some(directory) = directories.pop() {
        for entry in fs::read_dir(directory).fixture("list owned fixture") {
            let path = entry.fixture("fixture entry").path();
            let metadata = fs::symlink_metadata(&path).fixture("fixture metadata");
            if metadata.is_dir() {
                directories.push(path);
            } else {
                assert!(metadata.is_file());
                files.insert(
                    path.strip_prefix(root)
                        .fixture("relative fixture path")
                        .to_owned(),
                    fs::read(path).fixture("fixture bytes"),
                );
            }
        }
    }
    files
}
