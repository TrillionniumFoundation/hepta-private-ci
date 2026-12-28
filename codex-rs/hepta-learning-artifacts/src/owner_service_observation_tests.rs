//! Original151 observation and ACK-failure assertions on the current owner.
use super::original_publication_tests::*;
use super::*;
use crate::ArtifactOwnerCurrentReaderV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
#[cfg(any(target_os = "linux", target_os = "macos"))]
use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;
use std::fs;
use std::sync::atomic::Ordering;
#[cfg(any(target_os = "linux", target_os = "macos"))]
use std::time::Instant;

struct TestDir(PathBuf);
impl TestDir {
    fn new() -> Self {
        let path = artifact_test_dir().keep();
        Self(
            path.canonicalize()
                .fixture("canonical original owner fixture"),
        )
    }
}
impl Drop for TestDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[test]
fn named_owner_service_publishes_retries_and_reopens_from_current_head() {
    let directory = TestDir::new();
    let key = key();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope());
    let scope_digest = withdrawals.scope_digest().fixture("scope digest");

    let mut service = LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
        root: directory.0.clone(),
        trust: trust(&key, scope_digest),
        writer_lease: lease(&key, scope_digest),
        required_current_head: None,
        withdrawal_registry: withdrawals.clone(),
        storage_binding: digest("binding"),
        now: 20,
    })
    .fixture("open service");

    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        &withdrawals,
        withdrawals.head_digest(),
        manifest(),
        /*now*/ 20,
    )
    .fixture("admission for head calculation");
    let mut staged = ArtifactRegistry::new();
    let preview = ArtifactPublicationTransactionV1::begin(
        id("operation"),
        admission,
        &withdrawals,
        &staged,
        predecessor,
        /*now*/ 20,
    )
    .fixture("preview");
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, /*now*/ 20)
        .fixture("preview registration");
    let request = publish_request(
        &key,
        &withdrawals,
        predecessor,
        staged.snapshot().head_digest,
    );

    service
        .host
        .acknowledgement_sync_fault
        .store(/*val*/ true, Ordering::Relaxed);
    assert!(matches!(
        service.publish(request.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
    assert_eq!(
        service
            .host
            .recover_publication(&request.operation_id)
            .fixture("read uncertain acknowledgement")
            .fixture("acknowledgement exists")
            .checkpoint
            .phase,
        ArtifactPublicationPhaseV1::Acknowledged
    );
    assert!(matches!(
        service.current_registry_view(/*now*/ 20),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(operation_id))
            if operation_id == request.operation_id
    ));
    let mut mismatched_retry = request.clone();
    mismatched_retry.signed_current_head.binding = digest("foreign-binding");
    assert!(matches!(
        service.publish(mismatched_retry),
        Err(LearningArtifactOwnerServiceError::RequestMismatch)
    ));
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
    assert!(matches!(
        service.current_registry_view(/*now*/ 20),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(operation_id))
            if operation_id == request.operation_id
    ));
    // An exact retry must actually sync existing ACK bytes; readable equality
    // alone cannot settle the uncertainty. Inject failure at that retry sync.
    service
        .host
        .acknowledgement_sync_fault
        .store(/*val*/ true, Ordering::Relaxed);
    assert!(matches!(
        service.publish(request.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
    let receipt = service
        .publish(request.clone())
        .fixture("reconcile and sync acknowledgement");
    assert_eq!(
        service.registry().snapshot().head_digest,
        receipt.registry_head_digest
    );
    let retry = service.publish(request.clone()).fixture("terminal retry");
    assert_eq!(retry, receipt);
    let current_view = service
        .current_registry_view(/*now*/ 20)
        .fixture("authenticated current registry view");
    assert_eq!(
        current_view.receipt().head_digest,
        receipt.registry_head_digest
    );
    assert!(!current_view.witness_digest().is_zero());
    assert!(!current_view.trust_digest().is_zero());
    let current = request.signed_current_head;
    drop(service);

    let reopened = LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
        root: directory.0.clone(),
        trust: trust(&key, scope_digest),
        writer_lease: lease(&key, scope_digest),
        required_current_head: Some(current),
        withdrawal_registry: withdrawals,
        storage_binding: digest("binding"),
        now: 21,
    })
    .fixture("reopen service");
    assert_eq!(
        reopened.registry().snapshot().head_digest,
        receipt.registry_head_digest
    );
    assert!(reopened.recovery_required().is_none());
    assert_eq!(
        reopened
            .current_registry_view(/*now*/ 21)
            .fixture("reopened authenticated current view")
            .receipt()
            .head_digest,
        receipt.registry_head_digest
    );
}

#[test]
fn current_view_is_fenced_until_unacknowledged_publication_is_reconciled() {
    let directory = TestDir::new();
    let key = key();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope());
    let scope_digest = withdrawals.scope_digest().fixture("scope digest");
    let config = LearningArtifactOwnerServiceConfigV1 {
        root: directory.0.clone(),
        trust: trust(&key, scope_digest),
        writer_lease: lease(&key, scope_digest),
        required_current_head: None,
        withdrawal_registry: withdrawals.clone(),
        storage_binding: digest("binding"),
        now: 20,
    };
    let service = LearningArtifactOwnerService::open(config.clone()).fixture("open service");
    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        &withdrawals,
        withdrawals.head_digest(),
        manifest(),
        /*now*/ 20,
    )
    .fixture("admission");
    let mut staged = service.registry().clone();
    let mut transaction = service
        .host
        .begin_publication(
            id("operation"),
            admission,
            &withdrawals,
            &staged,
            predecessor,
            /*now*/ 20,
        )
        .fixture("durable publication intent");
    service
        .host
        .stage_compatibility_registration(&transaction, &mut staged, /*now*/ 20)
        .fixture("stage registration");
    let request = publish_request(
        &key,
        &withdrawals,
        predecessor,
        staged.snapshot().head_digest,
    );
    service
        .host
        .ensure_payload_durable(&mut transaction, &staged, &request.payload, /*now*/ 20)
        .fixture("durable payload");
    service
        .host
        .ensure_registry_durable(
            &mut transaction,
            &staged,
            &withdrawals,
            digest("binding"),
            /*now*/ 20,
        )
        .fixture("durable registry");
    service
        .host
        .ensure_witness_durable(
            &mut transaction,
            &request.signed_current_head,
            &withdrawals,
            /*now*/ 20,
        )
        .fixture("durable CURRENT before acknowledgement");
    drop(service);

    let mut reopened = LearningArtifactOwnerService::open(config).fixture("reopen service");
    // CURRENT is authentic, but the durable operation still needs its ACK.
    reopened
        .host
        .current_registry_view(/*now*/ 20)
        .fixture("host CURRENT exists");
    assert!(matches!(
        reopened.current_registry_view(/*now*/ 20),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(operation_id))
            if operation_id == id("operation")
    ));
    reopened
        .publish(request)
        .fixture("reconcile exact publication");
    reopened
        .current_registry_view(/*now*/ 20)
        .fixture("CURRENT after reconciliation");
}

#[test]
fn corrupt_checkpoint_reconciliation_keeps_current_use_and_restart_closed() {
    let directory = TestDir::new();
    let key = key();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope());
    let scope_digest = withdrawals.scope_digest().fixture("scope digest");
    let config = LearningArtifactOwnerServiceConfigV1 {
        root: directory.0.clone(),
        trust: trust(&key, scope_digest),
        writer_lease: lease(&key, scope_digest),
        required_current_head: None,
        withdrawal_registry: withdrawals.clone(),
        storage_binding: digest("binding"),
        now: 20,
    };
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("open service");
    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        &withdrawals,
        withdrawals.head_digest(),
        manifest(),
        /*now*/ 20,
    )
    .fixture("admission");
    let mut staged = service.registry().clone();
    let transaction = service
        .host
        .begin_publication(
            id("operation"),
            admission,
            &withdrawals,
            &staged,
            predecessor,
            /*now*/ 20,
        )
        .fixture("durable prepared intent");
    service
        .host
        .stage_compatibility_registration(&transaction, &mut staged, /*now*/ 20)
        .fixture("stage registration");
    let request = publish_request(
        &key,
        &withdrawals,
        predecessor,
        staged.snapshot().head_digest,
    );
    let operation_digest = Digest32::of_bytes(request.operation_id.as_str().as_bytes());
    let checkpoint = directory
        .0
        .join("transactions")
        .join(format!("{operation_digest}-0.checkpoint"));
    let original = fs::read(&checkpoint).fixture("read prepared checkpoint");
    fs::write(&checkpoint, b"corrupt prepared checkpoint").fixture("inject corrupt write");
    assert!(matches!(
        service.publish(request.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CheckpointMismatch
        ))
    ));
    assert_eq!(service.recovery_required(), Some(&id("operation")));
    assert!(matches!(
        service.current_registry_view(/*now*/ 20),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(operation_id))
            if operation_id == id("operation")
    ));
    drop(service);
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CheckpointMismatch
        ))
    ));
    // An independently retained exact checkpoint repairs the test fault;
    // startup still requires reconciliation instead of forgetting the intent.
    fs::write(checkpoint, original).fixture("restore exact fixture checkpoint");
    let mut reopened = LearningArtifactOwnerService::open(config).fixture("reopen repaired store");
    assert_eq!(reopened.recovery_required(), Some(&id("operation")));
    reopened
        .publish(request)
        .fixture("reconcile exact publication");
    reopened
        .current_registry_view(/*now*/ 20)
        .fixture("use reconciled CURRENT");
}

#[cfg(any(target_os = "linux", target_os = "macos"))]
fn published() -> (
    TestDir,
    LearningArtifactOwnerServiceConfigV1,
    LearningArtifactOwnerService,
    LearningArtifactPublishRequestV1,
) {
    let directory = TestDir::new();
    let key = key();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope());
    let scope_digest = withdrawals.scope_digest().fixture("scope");
    let config = LearningArtifactOwnerServiceConfigV1 {
        root: directory.0.clone(),
        trust: trust(&key, scope_digest),
        writer_lease: lease(&key, scope_digest),
        required_current_head: None,
        withdrawal_registry: withdrawals.clone(),
        storage_binding: digest("binding"),
        now: 20,
    };
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("open");
    let mut request = publish_request(&key, &withdrawals, Digest32::ZERO, digest("pending"));
    let preview = ArtifactPublicationTransactionV1::begin(
        request.operation_id.clone(),
        request.admission.clone(),
        &withdrawals,
        service.registry(),
        Digest32::ZERO,
        /*now*/ 20,
    )
    .fixture("preview");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, /*now*/ 20)
        .fixture("stage");
    request.signed_current_head.witness.head_digest = staged.snapshot().head_digest;
    request.signed_current_head.signature = key
        .sign(&request.signed_current_head.signing_bytes())
        .to_bytes();
    service.publish(request.clone()).fixture("publish");
    (directory, config, service, request)
}

#[cfg(any(target_os = "linux", target_os = "macos"))]
#[test]
fn reader_requires_canonical_root_and_rejects_ancestor_aliases() {
    let (directory, config, service, _) = published();
    let anchor = service
        .host
        .discover_current_head(/*now*/ 20)
        .fixture("current")
        .fixture("anchor")
        .signed;
    let reader =
        ArtifactOwnerCurrentReaderV1::open(&directory.0, config.trust.clone(), anchor.clone())
            .fixture("canonical reader");
    pretty_assertions::assert_eq!(
        reader
            .current_registry_view(/*now*/ 20)
            .fixture("read")
            .receipt(),
        service
            .current_registry_view(/*now*/ 20)
            .fixture("owner read")
            .receipt()
    );

    let aliases = TestDir::new();
    let root_alias = aliases.0.join("root-alias");
    std::os::unix::fs::symlink(&directory.0, &root_alias).fixture("root alias");
    let parent_alias = aliases.0.join("parent-alias");
    std::os::unix::fs::symlink(directory.0.parent().fixture("owner parent"), &parent_alias)
        .fixture("parent alias");
    let through_parent = parent_alias.join(directory.0.file_name().fixture("owner name"));
    for root in [root_alias, through_parent] {
        assert!(matches!(
            ArtifactOwnerCurrentReaderV1::open(root, config.trust.clone(), anchor.clone()),
            Err(ArtifactOwnerHostError::CurrentObservationFence)
        ));
    }
}

#[cfg(any(target_os = "linux", target_os = "macos"))]
#[test]
fn reader_requires_existing_observation_inode_and_never_recreates_it() {
    let (directory, config, service, _) = published();
    let anchor = service
        .host
        .discover_current_head(/*now*/ 20)
        .fixture("current")
        .fixture("anchor")
        .signed;
    let reader =
        ArtifactOwnerCurrentReaderV1::open(&directory.0, config.trust.clone(), anchor.clone())
            .fixture("reader");
    let lock = directory.0.join("writer/current-observation.lock");
    let original = fs::read(&lock).fixture("retained lock bytes");
    fs::remove_file(&lock).fixture("remove lock");
    assert!(reader.current_registry_view(/*now*/ 20).is_err());
    assert!(ArtifactOwnerCurrentReaderV1::open(&directory.0, config.trust, anchor).is_err());
    assert!(!lock.exists(), "reader must not bootstrap a missing fence");
    fs::write(&lock, original).fixture("same bytes, different inode");
    assert!(matches!(
        reader.current_registry_view(/*now*/ 20),
        Err(ArtifactOwnerHostError::CurrentObservationFence)
    ));
    assert!(matches!(
        service.host.acquire_current_observation_exclusive(),
        Err(ArtifactOwnerHostError::CurrentObservationFence)
    ));
}

#[cfg(any(target_os = "linux", target_os = "macos"))]
#[test]
fn reader_rejects_noncanonical_checkpoint_copies_and_unknown_entries() {
    for checkpoint_copy in [false, true] {
        let (directory, config, service, _) = published();
        let anchor = service
            .host
            .discover_current_head(/*now*/ 20)
            .fixture("current")
            .fixture("anchor")
            .signed;
        let reader = ArtifactOwnerCurrentReaderV1::open(&directory.0, config.trust, anchor)
            .fixture("reader");
        let transactions = directory.0.join("transactions");
        if checkpoint_copy {
            let ack = fs::read_dir(&transactions)
                .fixture("entries")
                .map(|entry| entry.fixture("entry").path())
                .find(|path| path.to_string_lossy().ends_with("-4.checkpoint"))
                .fixture("ACK path");
            fs::copy(ack, transactions.join("noncanonical.checkpoint"))
                .fixture("copied valid checkpoint");
        } else {
            fs::write(transactions.join("ignored.extension"), b"ignored").fixture("unknown entry");
        }
        assert!(matches!(
            reader.current_registry_view(/*now*/ 20),
            Err(ArtifactOwnerHostError::CheckpointMismatch)
        ));
    }
}

#[cfg(any(target_os = "linux", target_os = "macos"))]
#[test]
fn current_directory_bounds_count_every_entry_before_decoding_unique_operations() {
    let (directory, config, service, _) = published();
    let anchor = service
        .host
        .discover_current_head(/*now*/ 20)
        .fixture("current")
        .fixture("anchor")
        .signed;
    let reader =
        ArtifactOwnerCurrentReaderV1::open(&directory.0, config.trust, anchor).fixture("reader");
    // Unknown names would previously evade the unique-operation set entirely.
    for index in 0..20_481 {
        fs::write(
            directory
                .0
                .join("transactions")
                .join(format!("extra-{index}.ignored")),
            b"",
        )
        .fixture("entry");
    }
    assert!(matches!(
        reader.current_registry_view(/*now*/ 20),
        Err(ArtifactOwnerHostError::Capacity)
    ));
    assert!(matches!(
        service.host.current_registry_view(/*now*/ 20),
        Err(ArtifactOwnerHostError::Capacity)
    ));
}

#[cfg(any(target_os = "linux", target_os = "macos"))]
#[test]
fn signed_snapshot_replaced_by_fifo_rejects_before_blocking_open() {
    let (directory, config, service, _) = published();
    let anchor = service
        .host
        .discover_current_head(/*now*/ 20)
        .fixture("current")
        .fixture("anchor")
        .signed;
    let receipt = service
        .current_registry_view(/*now*/ 20)
        .fixture("original current")
        .receipt();
    let reader =
        ArtifactOwnerCurrentReaderV1::open(&directory.0, config.trust, anchor).fixture("reader");
    let snapshot = directory.0.join("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ));
    fs::remove_file(&snapshot).fixture("remove snapshot");
    let status = std::process::Command::new("mkfifo")
        .arg(&snapshot)
        .status()
        .fixture("mkfifo");
    assert!(status.success());
    let started = Instant::now();
    assert!(matches!(
        reader.current_registry_view(/*now*/ 20),
        Err(ArtifactOwnerHostError::CurrentObservationFence)
    ));
    assert!(
        started.elapsed().as_secs() < 1,
        "FIFO must fail before a blocking read"
    );
}

#[cfg(any(target_os = "linux", target_os = "macos"))]
#[test]
fn observation_lock_blocks_publication_without_releasing_the_original_writer() {
    let (directory, config, mut service, request) = published();
    let reader = ArtifactOwnerCurrentReaderV1::open(
        &directory.0,
        config.trust.clone(),
        request.signed_current_head.clone(),
    )
    .fixture("strict reader");
    let observation = service
        .host
        .acquire_current_observation_exclusive()
        .fixture("held O");
    assert!(matches!(
        service.publish(request.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentObservationBusy
        ))
    ));
    assert!(service.recovery_required().is_none());
    assert!(matches!(
        reader.current_registry_view(/*now*/ 20),
        Err(ArtifactOwnerHostError::CurrentObservationBusy)
    ));
    assert!(matches!(
        LearningArtifactOwnerService::open(config),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterFenceBusy
        ))
    ));
    drop(observation);
    let receipt = service.publish(request).fixture("exact ACK reconciliation");
    assert_eq!(
        reader
            .current_registry_view(/*now*/ 20)
            .fixture("settled read")
            .receipt()
            .head_digest,
        receipt.registry_head_digest
    );
}

#[cfg(any(target_os = "linux", target_os = "macos"))]
#[test]
fn strict_reader_refuses_missing_ack_after_writer_exit_and_does_not_recreate_it() {
    let (directory, config, service, request) = published();
    let reader =
        ArtifactOwnerCurrentReaderV1::open(&directory.0, config.trust, request.signed_current_head)
            .fixture("strict reader");
    let acknowledgement = directory.0.join("transactions").join(format!(
        "{}-4.checkpoint",
        Digest32::of_bytes(request.operation_id.as_str().as_bytes())
    ));
    drop(service);
    fs::remove_file(&acknowledgement).fixture("retain actual WitnessDurable without ACK");
    assert!(matches!(
        reader.current_registry_view(/*now*/ 20),
        Err(ArtifactOwnerHostError::CurrentObservationUnsettled)
    ));
    assert!(
        !acknowledgement.exists(),
        "observation must never create ACK"
    );
}

#[cfg(unix)]
#[test]
fn new_owner_directories_are_private_without_process_umask_changes() {
    use std::os::unix::fs::PermissionsExt;

    let directory = TestDir::new();
    let root = directory.0.join("new-owner");
    let key = key();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope());
    let scope_digest = withdrawals.scope_digest().fixture("scope digest");
    let host = LearningArtifactOwnerHost::open(
        &root,
        trust(&key, scope_digest),
        lease(&key, scope_digest),
        /*now*/ 20,
    )
    .fixture("create the actual private owner directories");

    for relative in [
        "",
        "writer",
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        let metadata = fs::symlink_metadata(root.join(relative)).fixture("directory metadata");
        assert!(metadata.is_dir());
        assert_eq!(metadata.permissions().mode() & 0o077, 0);
    }
    drop(host);

    // Existing directories are caller-owned inputs. A reopen must not chmod
    // them while setting the creation policy for a new owner hierarchy.
    let existing_root = directory.0.join("existing-owner");
    for relative in [
        "",
        "writer",
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        let path = existing_root.join(relative);
        fs::create_dir(&path).fixture("create preexisting directory");
        fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o750))
            .fixture("set retained preexisting directory mode");
    }
    let existing_host = LearningArtifactOwnerHost::open(
        &existing_root,
        trust(&key, scope_digest),
        lease(&key, scope_digest),
        /*now*/ 20,
    )
    .fixture("open owner without repairing preexisting directory modes");
    for relative in [
        "",
        "writer",
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        let metadata =
            fs::symlink_metadata(existing_root.join(relative)).fixture("retained directory mode");
        assert_eq!(metadata.permissions().mode() & 0o777, 0o750);
    }
    drop(existing_host);
}
