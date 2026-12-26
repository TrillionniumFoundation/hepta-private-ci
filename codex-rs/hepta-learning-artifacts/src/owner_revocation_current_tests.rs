//! Original revocation oracles exercised through the current V2 owner.
use super::*;
use crate::ArtifactEvent;
use crate::ArtifactOwnerCurrentReaderV1;
use crate::ArtifactOwnerPublicationCheckpointV1;
use crate::ArtifactRegistry;
use crate::RegistrySnapshotReceipt;
use crate::admit_manifest_at_withdrawal_head_v3;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::fs;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

fn files(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    let mut result = BTreeMap::new();
    for directory in [
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        for entry in fs::read_dir(root.join(directory)).fixture("owner directory") {
            let entry = entry.fixture("entry");
            result.insert(
                PathBuf::from(directory).join(entry.file_name()),
                fs::read(entry.path()).fixture("owner file"),
            );
        }
    }
    result
}

fn draft_publish(
    service: &LearningArtifactOwnerService,
    name: &str,
    parent: Option<&str>,
    now: u64,
) -> (
    LearningArtifactPublishRequestV1,
    ArtifactPublicationTransactionV1,
    ArtifactRegistry,
) {
    let mut candidate = manifest();
    candidate.artifact_id = id(name);
    if let Some(parent) = parent {
        candidate.predecessor_ids = vec![id(parent)];
        candidate.generation = service
            .registry()
            .manifest(&id(parent))
            .fixture("parent manifest")
            .generation
            .next()
            .fixture("model generation");
    }
    let withdrawals = service.withdrawal_registry();
    let admission = admit_manifest_at_withdrawal_head_v3(
        withdrawals,
        withdrawals.head_digest(),
        candidate,
        now,
    )
    .fixture("actual V3 admission");
    let previous = service
        .host
        .discover_current_head(now)
        .fixture("current head")
        .fixture("published head");
    let predecessor = service.registry().snapshot().head_digest;
    let mut request = publish_request(&key(), withdrawals, predecessor, digest("preview"));
    request.operation_id = id(&format!("publish-{name}"));
    request.admission = admission;
    request.now = now;
    request.signed_current_head.witness.generation = previous
        .signed
        .witness
        .generation
        .next()
        .fixture("head generation");
    request.signed_current_head.witness.issued_at = now;
    let transaction = ArtifactPublicationTransactionV1::begin(
        request.operation_id.clone(),
        request.admission.clone(),
        withdrawals,
        service.registry(),
        predecessor,
        now,
    )
    .fixture("publication preview");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&transaction, &mut staged, now)
        .fixture("actual registration projection");
    request.signed_current_head.witness.head_digest = staged.snapshot().head_digest;
    request.signed_current_head.signature = key()
        .sign(&request.signed_current_head.signing_bytes())
        .to_bytes();
    (request, transaction, staged)
}

fn publish_named(
    service: &mut LearningArtifactOwnerService,
    name: &str,
    parent: Option<&str>,
    now: u64,
) -> LearningArtifactPublishRequestV1 {
    let (request, _, _) = draft_publish(service, name, parent, now);
    service
        .publish(request.clone())
        .fixture("ordinary signed publication");
    request
}

fn request_for(
    service: &LearningArtifactOwnerService,
    event: &str,
    target: &str,
    now: u64,
) -> LearningArtifactRevokeRequestV1 {
    let previous = service
        .host
        .discover_current_head(now)
        .fixture("actual current")
        .fixture("published current");
    let change = StateChange {
        event_id: id(event),
        artifact_id: id(target),
        evaluator_id: id("owner-authority"),
        reason_digest: digest("administrative-reason"),
    };
    let predecessor = service.registry().snapshot().head_digest;
    let mut registry = service.registry().clone();
    registry
        .append(ArtifactEvent::Revoke(change.clone()))
        .fixture("denial preview");
    let mut signed = previous.signed;
    signed.witness.generation = signed.witness.generation.next().fixture("head generation");
    signed.witness.predecessor_head_digest = predecessor;
    signed.witness.head_digest = registry.snapshot().head_digest;
    signed.witness.issued_at = now;
    signed.signature = key().sign(&signed.signing_bytes()).to_bytes();
    LearningArtifactRevokeRequestV1 {
        operation_id: change.event_id.clone(),
        change,
        signed_current_head: signed,
        expected_registry_predecessor_head: predecessor,
        now,
    }
}

fn resign(request: &mut LearningArtifactRevokeRequestV1) {
    request.signed_current_head.signature = key()
        .sign(&request.signed_current_head.signing_bytes())
        .to_bytes();
}

fn prepared_cut(
    service: &mut LearningArtifactOwnerService,
    request: &LearningArtifactRevokeRequestV1,
) {
    *service
        .host
        .revocation_checkpoint_sync_fault
        .lock()
        .fixture("fault lock") = Some(ArtifactPublicationPhaseV1::Prepared);
    assert!(matches!(
        service.revoke_current(request.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
}

fn checkpoint(
    service: &LearningArtifactOwnerService,
    operation: &StableId,
) -> ArtifactOwnerPublicationCheckpointV1 {
    service
        .host
        .recover_publication(operation)
        .fixture("actual phase recovery")
        .fixture("actual operation")
        .checkpoint
}

fn checkpoint_path(
    root: &Path,
    operation: &StableId,
    phase: ArtifactPublicationPhaseV1,
) -> PathBuf {
    let phase = match phase {
        ArtifactPublicationPhaseV1::Prepared => 0,
        ArtifactPublicationPhaseV1::PayloadDurable => 1,
        ArtifactPublicationPhaseV1::RegistryDurable => 2,
        ArtifactPublicationPhaseV1::WitnessDurable => 3,
        ArtifactPublicationPhaseV1::Acknowledged => 4,
    };
    root.join("transactions").join(format!(
        "{}-{phase}.checkpoint",
        Digest32::of_bytes(operation.as_str().as_bytes())
    ))
}

fn snapshot_path(root: &Path, receipt: RegistrySnapshotReceipt) -> PathBuf {
    root.join("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ))
}

fn private_create(path: &Path, bytes: &[u8]) {
    let mut options = fs::OpenOptions::new();
    options
        .write(/*write*/ true)
        .create_new(/*create_new*/ true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(/*mode*/ 0o600);
    }
    let mut file = options.open(path).fixture("private fixture file");
    file.write_all(bytes)
        .fixture("restore exact original bytes");
    file.sync_all().fixture("sync restored fixture");
}

fn assert_pending<T>(result: Result<T, ArtifactOwnerHostError>) {
    assert!(matches!(
        result,
        Err(ArtifactOwnerHostError::CurrentObservationUnsettled)
    ));
}

fn checked_reader(
    config: &LearningArtifactOwnerServiceConfigV1,
    floor: SignedCurrentArtifactHeadV1,
    now: u64,
) -> ArtifactOwnerCurrentReaderV1 {
    ArtifactOwnerCurrentReaderV1::open_existing(&config.root, config.trust.clone(), floor, now)
        .fixture("independently retained CURRENT floor")
}

#[test]
fn revoke_publishes_real_current_propagates_ancestry_and_late_retry_never_rewinds() {
    let (directory, mut config, mut service, _) = published();
    publish_named(&mut service, "child", Some("candidate"), /*now*/ 20);
    publish_named(
        &mut service,
        "unrelated",
        /*parent*/ None,
        /*now*/ 20,
    );
    let floor = service
        .host
        .discover_current_head(/*now*/ 20)
        .fixture("head")
        .fixture("floor")
        .signed;
    let reader = checked_reader(&config, floor, /*now*/ 20);
    let old = reader
        .current_registry_view_with_revocation_proof(/*now*/ 20)
        .fixture("old CURRENT");
    let payloads: BTreeMap<_, _> = files(&directory.root)
        .into_iter()
        .filter(|(path, _)| path.starts_with("payloads"))
        .collect();
    let request = request_for(&service, "revoke-parent", "candidate", /*now*/ 30);
    let receipt = service
        .revoke_current(request.clone())
        .fixture("current-authority denial");
    let current = reader
        .current_registry_view_with_revocation_proof(/*now*/ 30)
        .fixture("real denied CURRENT");
    let actual = checkpoint(&service, &request.operation_id);
    assert_eq!(
        current.receipt(),
        actual.registry_receipt.fixture("registry receipt")
    );
    assert_eq!(current.receipt().head_digest, receipt.registry_head_digest);
    assert_eq!(
        current.registry().state(&id("candidate")),
        Some(ArtifactState::Revoked)
    );
    assert!(!current.registry().is_eligible(&id("candidate")));
    assert!(!current.registry().is_eligible(&id("child")));
    assert!(current.registry().is_eligible(&id("unrelated")));
    assert!(old.registry().is_eligible(&id("child")));
    assert_eq!(
        payloads,
        files(&directory.root)
            .into_iter()
            .filter(|(path, _)| path.starts_with("payloads"))
            .collect()
    );
    assert_eq!(service.recovery_required(), None);
    publish_named(
        &mut service,
        "after-revoke",
        /*parent*/ None,
        /*now*/ 30,
    );
    let after = service.registry().snapshot();
    let before_retry = files(&directory.root);
    let mut retry = request.clone();
    retry.now = 31;
    assert_eq!(
        service
            .revoke_current(retry.clone())
            .fixture("late exact retry"),
        receipt
    );
    assert_eq!(files(&directory.root), before_retry);
    assert_eq!(service.registry().snapshot(), after);
    config.required_current_head = Some(
        service
            .host
            .discover_current_head(/*now*/ 31)
            .fixture("latest")
            .fixture("latest exists")
            .signed,
    );
    config.now = 32;
    drop(service);
    let mut service = LearningArtifactOwnerService::open(config).fixture("anchored reopen");
    retry.now = 32;
    assert_eq!(
        service
            .revoke_current(retry)
            .fixture("reopened exact retry"),
        receipt
    );
    assert_eq!(service.registry().snapshot(), after);
}

#[test]
fn revoke_invalid_authority_actor_successor_and_multi_event_heads_leave_no_intent() {
    let (directory, config, mut service, _) = published();
    publish_named(
        &mut service,
        "second",
        /*parent*/ None,
        /*now*/ 20,
    );
    let request = request_for(&service, "revoke-target", "candidate", /*now*/ 20);
    let before = files(&directory.root);
    for mutation in 0..9 {
        let mut changed = request.clone();
        match mutation {
            0 => changed.signed_current_head.signature[0] ^= 1,
            1 => {
                changed.change.evaluator_id = id("invented-independent-evaluator");
                let mut renamed = service.registry().clone();
                renamed
                    .append(ArtifactEvent::Revoke(changed.change.clone()))
                    .fixture("otherwise valid fake-actor event");
                changed.signed_current_head.witness.head_digest = renamed.snapshot().head_digest;
                resign(&mut changed);
            }
            2 => {
                changed.signed_current_head.witness.generation = changed
                    .signed_current_head
                    .witness
                    .generation
                    .next()
                    .fixture("gap");
                resign(&mut changed);
            }
            3 => {
                changed.signed_current_head.witness.predecessor_head_digest =
                    digest("wrong predecessor");
                resign(&mut changed);
            }
            4 => {
                changed.signed_current_head.binding = digest("other binding");
                resign(&mut changed);
            }
            5 => {
                changed.signed_current_head.withdrawal_scope_digest = digest("other scope");
                resign(&mut changed);
            }
            6 => changed.change.reason_digest = Digest32::ZERO,
            7 => changed.change.artifact_id = id("unknown"),
            8 => {
                let mut two = service.registry().clone();
                two.append(ArtifactEvent::Revoke(changed.change.clone()))
                    .fixture("first event");
                two.append(ArtifactEvent::Revoke(StateChange {
                    event_id: id("second-event"),
                    artifact_id: id("second"),
                    evaluator_id: id("owner-authority"),
                    reason_digest: digest("second-reason"),
                }))
                .fixture("second event");
                changed.signed_current_head.witness.head_digest = two.snapshot().head_digest;
                resign(&mut changed);
            }
            _ => unreachable!("fixed original controls"),
        }
        assert!(service.revoke_current(changed).is_err());
        assert_eq!(files(&directory.root), before);
        assert_eq!(service.recovery_required(), None);
        assert!(
            service
                .host
                .recover_publication(&request.operation_id)
                .fixture("no durable invalid intent")
                .is_none()
        );
    }
    drop(service);
    let mut config = config;
    let mut producer_signer = config.trust.head_signers[0].clone();
    producer_signer.signer_id = id("trainer");
    config.trust.head_signers.push(producer_signer);
    let mut service =
        LearningArtifactOwnerService::open(config).fixture("producer signer is trusted");
    let mut self_evaluation = request;
    self_evaluation.change.evaluator_id = id("trainer");
    self_evaluation.signed_current_head.witness.signer_id = id("trainer");
    resign(&mut self_evaluation);
    let before = files(&directory.root);
    assert!(matches!(
        service.revoke_current(self_evaluation),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterLeaseContext
        ))
    ));
    assert_eq!(files(&directory.root), before);
}

#[test]
fn revoke_real_stage_interruptions_and_existing_effect_files_resume_exactly() {
    // Actual V2 phase writes and the same effect helpers used by production.
    // These are stage interruptions, not a claim of killing a mid-write process.
    for stage in [
        "prepared",
        "snapshot-effect",
        "registry",
        "head-effect",
        "head",
        "ack",
    ] {
        let (directory, mut config, mut service, mut request) = published();
        let mut staged = service.registry().clone();
        staged
            .append(ArtifactEvent::Revoke(request.change.clone()))
            .fixture("exact successor");
        let phase = match stage {
            "prepared" | "snapshot-effect" => ArtifactPublicationPhaseV1::Prepared,
            "registry" | "head-effect" => ArtifactPublicationPhaseV1::RegistryDurable,
            "head" => ArtifactPublicationPhaseV1::WitnessDurable,
            "ack" => ArtifactPublicationPhaseV1::Acknowledged,
            _ => unreachable!("fixed original cuts"),
        };
        *service
            .host
            .revocation_checkpoint_sync_fault
            .lock()
            .fixture("fault lock") = Some(phase);
        assert!(matches!(
            service.revoke_current(request.clone()),
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::Indeterminate
            ))
        ));
        if stage == "snapshot-effect" {
            service
                .host
                .persist_revocation_registry_effect_for_test(
                    &staged,
                    request.signed_current_head.binding,
                )
                .fixture("real snapshot effect before its phase");
        }
        if stage == "head-effect" {
            service
                .host
                .persist_revocation_head_effect_for_test(&request)
                .fixture("real signed head before its phase");
            assert!(
                !service
                    .host
                    .current_registry_view(/*now*/ 20)
                    .fixture("head effect visible")
                    .registry()
                    .is_eligible(&id("candidate"))
            );
        }
        config.required_current_head = Some(
            service
                .host
                .discover_current_head(/*now*/ 20)
                .fixture("actual head")
                .fixture("head exists")
                .signed,
        );
        config.now = 30;
        drop(service);
        let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("real reopen");
        request.now = 30;
        let receipt = service
            .revoke_current(request.clone())
            .fixture("exact reconciliation");
        let reader = checked_reader(
            &config,
            request.signed_current_head.clone(),
            /*now*/ 30,
        );
        let current = reader
            .current_registry_view_with_revocation_proof(/*now*/ 30)
            .fixture("recovered exact current");
        assert_eq!(current.registry().records(), staged.records());
        assert_eq!(
            current.receipt(),
            checkpoint(&service, &request.operation_id)
                .registry_receipt
                .fixture("acknowledged registry")
        );
        assert_eq!(current.receipt().head_digest, receipt.registry_head_digest);
        assert_eq!(service.recovery_required(), None);
        let before = files(&directory.root);
        request.now = 31;
        assert_eq!(
            service
                .revoke_current(request)
                .fixture("terminal reconciliation"),
            receipt
        );
        assert_eq!(files(&directory.root), before);
    }
}

#[test]
fn revoke_and_original_registration_pending_intents_are_mutually_exclusive() {
    let (directory, _config, mut service, _) = published();
    let (register, preview, _) = draft_publish(
        &service,
        "unfinished-register",
        /*parent*/ None,
        /*now*/ 20,
    );
    service
        .host
        .begin_publication(
            register.operation_id.clone(),
            register.admission.clone(),
            service.withdrawal_registry(),
            service.registry(),
            register.expected_registry_predecessor_head,
            /*now*/ 20,
        )
        .fixture("real pending Register");
    let request = request_for(&service, "blocked-revoke", "candidate", /*now*/ 20);
    let before = files(&directory.root);
    assert!(matches!(
        service.revoke_current(request),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentObservationUnsettled
        ))
    ));
    assert_eq!(files(&directory.root), before);
    service
        .publish(register)
        .fixture("exact Register reconciliation");
    let mut completed = preview.snapshot();
    let acknowledged = checkpoint(&service, &completed.intent.operation_id);
    completed.phase = acknowledged.phase;
    completed.registry_receipt = acknowledged.registry_receipt;
    completed.witness_receipt = acknowledged.witness_receipt;
    completed.acknowledged_at = acknowledged.acknowledged_at;
    completed.state_digest = acknowledged.state_digest;
    let mut transaction = service
        .host
        .resume_publication(completed, /*now*/ 20)
        .fixture("actual completed Register transaction");
    assert_eq!(
        transaction.snapshot().phase,
        ArtifactPublicationPhaseV1::Acknowledged
    );
    let (blocked, _, _) = draft_publish(
        &service,
        "blocked-register",
        /*parent*/ None,
        /*now*/ 20,
    );
    let request = request_for(&service, "pending-revoke", "candidate", /*now*/ 20);
    prepared_cut(&mut service, &request);
    let before = files(&directory.root);
    assert_pending(service.host.begin_publication(
        blocked.operation_id.clone(),
        blocked.admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        blocked.expected_registry_predecessor_head,
        /*now*/ 20,
    ));
    let mut cloned = service.registry().clone();
    assert_pending(service.host.stage_compatibility_registration(
        &transaction,
        &mut cloned,
        /*now*/ 20,
    ));
    assert_pending(service.host.ensure_payload_durable(
        &mut transaction,
        service.registry(),
        b"payload",
        /*now*/ 20,
    ));
    assert_pending(service.host.ensure_registry_durable(
        &mut transaction,
        service.registry(),
        service.withdrawal_registry(),
        digest("binding"),
        /*now*/ 20,
    ));
    assert_pending(service.host.ensure_witness_durable(
        &mut transaction,
        &blocked.signed_current_head,
        service.withdrawal_registry(),
        /*now*/ 20,
    ));
    assert_pending(service.host.acknowledge(
        &mut transaction,
        service.withdrawal_registry(),
        /*now*/ 20,
    ));
    assert_pending(
        service
            .host
            .resume_publication(transaction.snapshot(), /*now*/ 20),
    );
    let mut unrelated = request.clone();
    unrelated.operation_id = id("other-operation");
    unrelated.change.event_id = unrelated.operation_id.clone();
    assert!(matches!(
        service.revoke_current(unrelated),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(_))
    ));
    let mut changed = request.clone();
    changed.change.reason_digest = digest("changed semantics");
    assert!(matches!(
        service.revoke_current(changed),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CheckpointMismatch
        ))
    ));
    assert!(matches!(
        service.publish(blocked),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(_))
    ));
    assert_eq!(files(&directory.root), before);
    service
        .revoke_current(request)
        .fixture("only exact revoke reconciles");
}

#[test]
fn revoke_pending_blocks_original_service_startup_and_acknowledged_fast_path() {
    let (directory, config, mut service, request) = published();
    let original = service
        .host
        .discover_current_head(/*now*/ 20)
        .fixture("original head")
        .fixture("original exists")
        .signed;
    let registered = publish_request(
        &key(),
        service.withdrawal_registry(),
        Digest32::ZERO,
        original.witness.head_digest,
    );
    prepared_cut(&mut service, &request);
    let path = checkpoint_path(
        &directory.root,
        &request.operation_id,
        ArtifactPublicationPhaseV1::Prepared,
    );
    let prepared = fs::read(&path).fixture("retain real V2 intent");
    drop(service);
    // Modern startup returns a fenced owner, rather than the old constructor
    // error. Neither a view nor the original publication replay can escape it.
    let mut recovered =
        LearningArtifactOwnerService::open(config.clone()).fixture("fenced startup");
    assert_eq!(recovered.recovery_required(), Some(&request.operation_id));
    assert!(recovered.current_registry_view(/*now*/ 20).is_err());
    assert!(matches!(
        recovered.publish(registered.clone()),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(_))
    ));
    assert_eq!(recovered.status(/*now*/ 20).terminal_replays, 0);
    drop(recovered);
    fs::remove_file(&path).fixture("temporarily remove genuine intent");
    let mut service =
        LearningArtifactOwnerService::open(config).fixture("open without pending intent");
    private_create(&path, &prepared);
    let before = files(&directory.root);
    assert!(matches!(
        service.publish(registered),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentObservationUnsettled
        ))
    ));
    assert_eq!(service.status(/*now*/ 20).terminal_replays, 0);
    assert_eq!(files(&directory.root), before);
}

#[test]
fn revoke_expired_pending_cannot_renew_authority_or_clear_the_writer_fence() {
    let (directory, mut config, mut service, mut request) = published();
    let (blocked, _, _) = draft_publish(
        &service,
        "cannot-bypass-expiry",
        /*parent*/ None,
        /*now*/ 20,
    );
    request.signed_current_head.witness.expires_at = 25;
    resign(&mut request);
    prepared_cut(&mut service, &request);
    let before = files(&directory.root);
    request.now = 26;
    assert!(service.revoke_current(request.clone()).is_err());
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
    let mut renewed = request.clone();
    renewed.signed_current_head.witness.expires_at = 1_000;
    resign(&mut renewed);
    assert!(matches!(
        service.revoke_current(renewed),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CheckpointMismatch
        ))
    ));
    assert_eq!(files(&directory.root), before);
    drop(service);
    config.now = 30;
    let mut service = LearningArtifactOwnerService::open(config).fixture("reopen pending expiry");
    request.now = 30;
    assert!(service.revoke_current(request.clone()).is_err());
    let mut blocked = blocked;
    blocked.now = 30;
    assert_pending(service.host.begin_publication(
        blocked.operation_id.clone(),
        blocked.admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        blocked.expected_registry_predecessor_head,
        /*now*/ 30,
    ));
    assert!(matches!(
        service.publish(blocked),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(_))
    ));
    assert_eq!(files(&directory.root), before);
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
}

#[test]
fn revoke_retries_recheck_current_writer_lease_and_head_trust() {
    for change in [
        "lease-expiry",
        "head-revocation",
        "head-key",
        "terminal-expiry",
    ] {
        let (directory, mut config, mut service, mut request) = published();
        if change == "lease-expiry" {
            drop(service);
            config.writer_lease.expires_at = 25;
            config.writer_lease.signature =
                key().sign(&config.writer_lease.signing_bytes()).to_bytes();
            service = LearningArtifactOwnerService::open(config.clone()).fixture("bounded lease");
        }
        if change == "terminal-expiry" {
            request.signed_current_head.witness.expires_at = 25;
            resign(&mut request);
            service
                .revoke_current(request.clone())
                .fixture("completed before expiry");
            publish_named(
                &mut service,
                "after-expiring-revoke",
                /*parent*/ None,
                /*now*/ 20,
            );
        } else {
            prepared_cut(&mut service, &request);
        }
        let before = files(&directory.root);
        if change == "head-revocation" || change == "head-key" {
            drop(service);
            if change == "head-revocation" {
                config.trust.head_signers[0].revoked_at = Some(25);
                service =
                    LearningArtifactOwnerService::open(config).fixture("before revocation time");
            } else {
                config.trust.head_signers[0].verifying_key =
                    SigningKey::from_bytes(&[7; 32]).verifying_key().to_bytes();
                // Modern service startup already authenticates CURRENT. A key
                // substitution therefore rejects before exposing an owner.
                assert!(LearningArtifactOwnerService::open(config).is_err());
                assert_eq!(files(&directory.root), before);
                continue;
            }
        }
        request.now = 30;
        if change == "terminal-expiry" {
            assert!(service.revoke(request.clone()).is_ok());
        }
        assert!(service.revoke_current(request).is_err());
        assert_eq!(files(&directory.root), before);
    }
}

#[test]
fn revoke_reader_refuses_damaged_real_phase_chains_prefixes_and_current_files() {
    for damage in [
        "gap",
        "identity",
        "truncation",
        "oversize",
        "filename",
        "old-snapshot",
        "new-receipt",
        "new-snapshot",
        "witness",
        "rollback",
        "cross-type",
    ] {
        let (directory, config, mut service, request) = published();
        let parent = checkpoint(&service, &id("operation"))
            .registry_receipt
            .fixture("real parent receipt");
        service
            .revoke_current(request.clone())
            .fixture("real V2 revocation");
        let reader = checked_reader(
            &config,
            request.signed_current_head.clone(),
            /*now*/ 20,
        );
        let original = checkpoint(&service, &request.operation_id);
        let path = checkpoint_path(&directory.root, &request.operation_id, original.phase);
        match damage {
            "gap" => {
                fs::remove_file(checkpoint_path(
                    &directory.root,
                    &request.operation_id,
                    ArtifactPublicationPhaseV1::RegistryDurable,
                ))
                .fixture("remove actual intermediate phase");
            }
            "identity" => {
                let mut changed = original.clone();
                changed.phase = ArtifactPublicationPhaseV1::Prepared;
                changed.registry_receipt = None;
                changed.witness_receipt = None;
                changed.acknowledged_at = None;
                changed
                    .revocation
                    .as_mut()
                    .fixture("V2 binding")
                    .change
                    .reason_digest = digest("different reason");
                fs::write(
                    checkpoint_path(&directory.root, &request.operation_id, changed.phase),
                    changed.revocation_test_bytes(),
                )
                .fixture("change one internally encoded phase");
            }
            "truncation" => fs::write(&path, b"truncated").fixture("truncate real checkpoint"),
            "oversize" => fs::write(&path, vec![b'x'; 16 * 1024 + 1])
                .fixture("exceed existing 16 KiB owner record limit"),
            "filename" => {
                fs::copy(
                    &path,
                    directory.root.join("transactions/foreign.checkpoint"),
                )
                .fixture("misnamed exact V2 checkpoint");
            }
            "old-snapshot" | "new-snapshot" => {
                let receipt = if damage == "old-snapshot" {
                    parent
                } else {
                    original.registry_receipt.fixture("real denied snapshot")
                };
                let path = snapshot_path(&directory.root, receipt);
                let mut bytes = fs::read(&path).fixture("real canonical snapshot");
                bytes[0] ^= 1;
                fs::write(path, bytes).fixture("physically damage snapshot");
            }
            "new-receipt" => {
                // Recompute the actual V2 state hash in every phase, retaining
                // the phase shape. A malformed checksum alone is not the oracle.
                for phase in [
                    ArtifactPublicationPhaseV1::Prepared,
                    ArtifactPublicationPhaseV1::RegistryDurable,
                    ArtifactPublicationPhaseV1::WitnessDurable,
                    ArtifactPublicationPhaseV1::Acknowledged,
                ] {
                    let mut changed = original.clone();
                    changed.phase = phase;
                    if phase == ArtifactPublicationPhaseV1::Prepared {
                        changed.registry_receipt = None;
                    } else {
                        changed
                            .registry_receipt
                            .as_mut()
                            .fixture("real receipt")
                            .records += 1;
                    }
                    if matches!(
                        phase,
                        ArtifactPublicationPhaseV1::Prepared
                            | ArtifactPublicationPhaseV1::RegistryDurable
                    ) {
                        changed.witness_receipt = None;
                    }
                    if phase != ArtifactPublicationPhaseV1::Acknowledged {
                        changed.acknowledged_at = None;
                    }
                    fs::write(
                        checkpoint_path(&directory.root, &request.operation_id, phase),
                        changed.revocation_test_bytes(),
                    )
                    .fixture("consistent forged receipt control");
                }
            }
            "witness" => {
                let receipt = original.witness_receipt.fixture("real witness");
                fs::remove_file(directory.root.join("witnesses").join(format!(
                    "{}-{}.witness",
                    request.signed_current_head.witness.generation.get(),
                    receipt.witness_digest,
                )))
                .fixture("remove actual witness");
            }
            "rollback" => {
                fs::remove_file(directory.root.join("heads").join(format!(
                    "{}-{}.head",
                    request.signed_current_head.witness.generation.get(),
                    Digest32::of_bytes(&request.signed_current_head.signing_bytes()),
                )))
                .fixture("remove actual latest signed head");
            }
            "cross-type" => {
                let mut registration = checkpoint(&service, &id("operation"));
                registration.registry_receipt = original.registry_receipt;
                registration.witness_receipt = original.witness_receipt;
                fs::write(
                    checkpoint_path(
                        &directory.root,
                        &registration.operation_id,
                        registration.phase,
                    ),
                    registration.revocation_test_bytes(),
                )
                .fixture("cross-type real receipt rejection control");
                assert!(matches!(
                    reader.current_registry_view_with_revocation_proof(/*now*/ 20),
                    Err(ArtifactOwnerHostError::IdentityConflict)
                ));
                assert!(matches!(
                    service.revoke_current(request.clone()),
                    Err(LearningArtifactOwnerServiceError::Host(
                        ArtifactOwnerHostError::IdentityConflict
                    ))
                ));
            }
            _ => unreachable!("fixed original damage controls"),
        }
        let after_damage = files(&directory.root);
        assert!(
            reader
                .current_registry_view_with_revocation_proof(/*now*/ 20)
                .is_err()
        );
        assert!(service.revoke_current(request).is_err());
        assert_eq!(files(&directory.root), after_damage);
    }
}
