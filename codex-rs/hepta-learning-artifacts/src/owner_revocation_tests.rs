//! Synthetic authority fixtures exercise real owner files and signing operations.

use super::*;
use crate::ArtifactState;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceError;
use crate::test_support::FixtureValue;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

#[path = "owner_revocation_test_support.rs"]
mod support;
use support::Case;
use support::files;
use support::test_digest as digest;
use support::test_id as id;

#[test]
fn revoke_publishes_real_current_propagates_ancestry_and_late_retry_never_rewinds() {
    let (mut case, mut owner) = Case::new("owner-authority");
    case.publish(&owner, "parent", /*parent*/ None);
    case.publish(&owner, "child", Some("parent"));
    case.publish(&owner, "unrelated", /*parent*/ None);
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        &case.root.0,
        case.trust.clone(),
        case.head.clone().fixture("floor"),
        20,
    )
    .fixture("real reader");
    let old = reader.current_registry_view(20).fixture("old current");
    let payloads: BTreeMap<_, _> = files(&case.root.0)
        .into_iter()
        .filter(|(path, _)| path.starts_with("payloads"))
        .collect();
    let request = case.request("revoke-parent", "parent");
    let receipt = owner
        .publish_revocation(request.clone(), 30)
        .fixture("revoke publication");
    let current = reader
        .current_registry_view(30)
        .fixture("discover real revoked current");
    assert_eq!(current.receipt(), receipt.registry_receipt);
    assert_eq!(
        current.registry().state(&id("parent")),
        Some(ArtifactState::Revoked)
    );
    assert!(!current.registry().is_eligible(&id("parent")));
    assert!(!current.registry().is_eligible(&id("child")));
    assert!(current.registry().is_eligible(&id("unrelated")));
    assert!(old.registry().is_eligible(&id("child")));
    assert_eq!(
        payloads,
        files(&case.root.0)
            .into_iter()
            .filter(|(path, _)| path.starts_with("payloads"))
            .collect()
    );
    assert_eq!(owner.pending_revocation().fixture("no pending"), None);
    case.refresh(&owner);
    case.publish(&owner, "after-revoke", /*parent*/ None);
    let after = owner
        .current_registry_view(30)
        .fixture("normal Register after Revoke");
    let before_retry = files(&case.root.0);
    assert_eq!(
        owner
            .publish_revocation(request.clone(), 31)
            .fixture("late exact terminal retry"),
        receipt
    );
    assert_eq!(files(&case.root.0), before_retry);
    assert_eq!(
        owner
            .current_registry_view(31)
            .fixture("no rewind")
            .registry()
            .snapshot(),
        after.registry().snapshot()
    );
    drop(owner);
    let mut owner = case.reopen(32);
    assert_eq!(
        owner
            .publish_revocation(request, 32)
            .fixture("reopened terminal retry"),
        receipt
    );
    assert_eq!(
        owner
            .current_registry_view(32)
            .fixture("reopened current")
            .registry()
            .snapshot(),
        after.registry().snapshot()
    );
}

#[test]
fn revoke_invalid_authority_actor_successor_and_multi_event_heads_leave_no_intent() {
    let (mut case, mut owner) = Case::new("owner-authority");
    case.publish(&owner, "target", /*parent*/ None);
    case.publish(&owner, "second", /*parent*/ None);
    let request = case.request("revoke-target", "target");
    let before = files(&case.root.0);
    for mutation in 0..9 {
        let mut changed = request.clone();
        match mutation {
            0 => changed.signed_current_head.signature[0] ^= 1,
            1 => {
                changed.change.evaluator_id = id("invented-independent-evaluator");
                let mut renamed = case.registry.clone();
                renamed
                    .append(ArtifactEvent::Revoke(changed.change.clone()))
                    .fixture("otherwise valid fake-actor event");
                changed.signed_current_head.witness.head_digest = renamed.snapshot().head_digest;
                case.resign(&mut changed);
            }
            2 => {
                changed.signed_current_head.witness.generation = changed
                    .signed_current_head
                    .witness
                    .generation
                    .next()
                    .fixture("skip");
                case.resign(&mut changed);
            }
            3 => {
                changed.signed_current_head.witness.predecessor_head_digest =
                    digest("wrong predecessor");
                case.resign(&mut changed);
            }
            4 => {
                changed.signed_current_head.binding = digest("other binding");
                case.resign(&mut changed);
            }
            5 => {
                changed.signed_current_head.withdrawal_scope_digest = digest("other scope");
                case.resign(&mut changed);
            }
            6 => changed.change.reason_digest = Digest32::ZERO,
            7 => changed.change.artifact_id = id("unknown"),
            8 => {
                let mut two = case.registry.clone();
                two.append(ArtifactEvent::Revoke(changed.change.clone()))
                    .fixture("first event");
                two.append(ArtifactEvent::Revoke(StateChange {
                    event_id: id("second-event"),
                    artifact_id: id("second"),
                    evaluator_id: case.actor.clone(),
                    reason_digest: digest("second-reason"),
                }))
                .fixture("second event");
                changed.signed_current_head.witness.head_digest = two.snapshot().head_digest;
                case.resign(&mut changed);
            }
            _ => unreachable!("bounded cases"),
        }
        assert!(owner.publish_revocation(changed, 20).is_err());
        assert_eq!(files(&case.root.0), before);
        assert_eq!(
            owner
                .pending_revocation()
                .fixture("invalid leaves no pending"),
            None
        );
    }
    let (mut self_case, mut self_owner) = Case::new("trainer");
    self_case.publish(&self_owner, "self-owned", /*parent*/ None);
    let request = ArtifactOwnerRevocationRequestV1 {
        change: StateChange {
            event_id: id("self-revoke"),
            artifact_id: id("self-owned"),
            evaluator_id: id("trainer"),
            reason_digest: digest("reason"),
        },
        signed_current_head: self_case.successor(digest("unreachable self-evaluation successor")),
    };
    let before = files(&self_case.root.0);
    assert!(matches!(
        self_owner.publish_revocation(request, 20),
        Err(ArtifactOwnerHostError::Registry(
            ArtifactRegistryError::ProducerSelfEvaluates(_)
        ))
    ));
    assert_eq!(files(&self_case.root.0), before);
}

#[test]
fn revoke_real_stage_interruptions_and_existing_effect_files_resume_exactly() {
    // The same private phase/effect routines are called by publish_revocation.
    // Each stop closes the real owner, then reopens against a retained floor.
    // This is a stage-interruption test, not a claimed mid-write process kill.
    for stage in [
        "prepared",
        "snapshot-effect",
        "registry",
        "head-effect",
        "head",
        "ack",
    ] {
        let (mut case, owner) = Case::new("owner-authority");
        case.publish(&owner, "target", /*parent*/ None);
        let request = case.request("revoke-target", "target");
        let (mut checkpoint, staged) = owner
            .prepare_revocation(&request, 20)
            .fixture("genuine preflight");
        checkpoint.persist(&owner.root).fixture("genuine Prepared");
        if stage == "snapshot-effect" {
            store::ensure_snapshot(&owner.root, &staged, checkpoint.registry_receipt)
                .fixture("real snapshot before phase acknowledgement");
        }
        if matches!(stage, "registry" | "head-effect" | "head" | "ack") {
            owner
                .persist_revocation_registry(&mut checkpoint, &staged)
                .fixture("registry phase");
        }
        if stage == "head-effect" {
            store::ensure_head_files(&owner, &checkpoint, 20)
                .fixture("real signed head before phase acknowledgement");
            assert!(
                !owner
                    .current_registry_view(20)
                    .fixture("head effect visible safely")
                    .registry()
                    .is_eligible(&id("target"))
            );
        }
        if matches!(stage, "head" | "ack") {
            owner
                .persist_revocation_head(&mut checkpoint, 20)
                .fixture("head phase");
        }
        if stage == "ack" {
            owner
                .acknowledge_revocation(&mut checkpoint, 20)
                .fixture("genuine ack");
        }
        drop(owner);
        let mut owner = case.reopen(30);
        let receipt = owner
            .publish_revocation(request.clone(), 30)
            .fixture("exact resumed operation");
        let current = owner.current_registry_view(30).fixture("recovered current");
        assert_eq!(current.registry().records(), staged.records());
        assert_eq!(current.receipt(), receipt.registry_receipt);
        assert_eq!(owner.pending_revocation().fixture("reconciled"), None);
        let before = files(&case.root.0);
        assert_eq!(
            owner
                .publish_revocation(request, 31)
                .fixture("exact terminal reconciliation"),
            receipt
        );
        assert_eq!(files(&case.root.0), before);
    }
}

fn assert_pending<T>(result: Result<T, ArtifactOwnerHostError>) {
    assert!(matches!(result, Err(ArtifactOwnerHostError::Indeterminate)));
}

#[test]
fn revoke_and_original_registration_pending_intents_are_mutually_exclusive() {
    let (mut case, mut owner) = Case::new("owner-authority");
    case.publish(&owner, "target", /*parent*/ None);
    let (admission, operation) = case.draft("unfinished-register", /*parent*/ None);
    owner
        .begin_publication(
            operation,
            admission,
            &case.withdrawals,
            &case.registry,
            case.registry.snapshot().head_digest,
            20,
        )
        .fixture("real pending Register");
    let request = case.request("blocked-revoke", "target");
    let before = files(&case.root.0);
    assert_pending(owner.publish_revocation(request, 20));
    assert_eq!(files(&case.root.0), before);
    let (_, mut registered) = case.publish(&owner, "unfinished-register", /*parent*/ None);
    let request = case.request("pending-revoke", "target");
    let (checkpoint, _) = owner
        .prepare_revocation(&request, 20)
        .fixture("validated revoke intent");
    checkpoint
        .persist(&owner.root)
        .fixture("real durable revoke Prepared");
    let (admission, operation) = case.draft("blocked-register", /*parent*/ None);
    let before = files(&case.root.0);
    assert_pending(owner.begin_publication(
        operation,
        admission,
        &case.withdrawals,
        &case.registry,
        case.registry.snapshot().head_digest,
        20,
    ));
    let mut cloned = case.registry.clone();
    assert_pending(owner.stage_compatibility_registration(&registered, &mut cloned, 20));
    assert_pending(owner.ensure_payload_durable(&mut registered, &case.registry, b"payload", 20));
    assert_pending(owner.ensure_registry_durable(
        &mut registered,
        &case.registry,
        &case.withdrawals,
        digest("binding"),
        20,
    ));
    assert_pending(owner.ensure_witness_durable(
        &mut registered,
        case.head.as_ref().fixture("head"),
        &case.withdrawals,
        20,
    ));
    assert_pending(owner.acknowledge(&mut registered, &case.withdrawals, 20));
    assert_pending(owner.resume_publication(registered.snapshot(), 20));
    assert_pending(owner.publish_revocation(case.request("other-operation", "target"), 20));
    let mut different = request.clone();
    different.change.reason_digest = digest("changed semantics");
    assert!(matches!(
        owner.publish_revocation(different, 20),
        Err(ArtifactOwnerHostError::IdentityConflict)
    ));
    assert_eq!(files(&case.root.0), before);
    owner
        .publish_revocation(request, 20)
        .fixture("only exact revoke can reconcile");
}

#[test]
fn revoke_pending_blocks_original_service_startup_and_acknowledged_fast_path() {
    let (mut case, owner) = Case::new("owner-authority");
    let (registered, _) = case.publish(&owner, "target", /*parent*/ None);
    let request = case.request("pending-revoke", "target");
    let (checkpoint, _) = owner
        .prepare_revocation(&request, 20)
        .fixture("real signed preflight");
    checkpoint.persist(&owner.root).fixture("real Prepared");
    let path = checkpoint.path(&case.root.0);
    let prepared = fs::read(&path).fixture("retain actual checkpoint bytes");
    drop(owner);
    assert!(matches!(
        LearningArtifactOwnerService::open(case.service_config()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
    // Negative store-restoration control: use bytes actually produced above,
    // not a fabricated ordinary registration checkpoint or a success fixture.
    fs::remove_file(&path).fixture("temporarily remove genuine revoke intent");
    let mut service = LearningArtifactOwnerService::open(case.service_config())
        .fixture("service without pending intent");
    fs::write(&path, prepared).fixture("restore genuine intent while service is live");
    let before = files(&case.root.0);
    assert!(matches!(
        service.publish(registered),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
    assert_eq!(service.status(20).terminal_replays, 0);
    assert_eq!(files(&case.root.0), before);
}

#[test]
fn revoke_expired_pending_cannot_renew_authority_or_clear_the_writer_fence() {
    let (mut case, mut owner) = Case::new("owner-authority");
    case.publish(&owner, "target", /*parent*/ None);
    let mut request = case.request("expiring-revoke", "target");
    request.signed_current_head.witness.expires_at = 25;
    case.resign(&mut request);
    let (checkpoint, _) = owner
        .prepare_revocation(&request, 20)
        .fixture("still-valid authorization");
    checkpoint
        .persist(&owner.root)
        .fixture("real pending intent");
    let before = files(&case.root.0);
    assert!(owner.publish_revocation(request.clone(), 26).is_err());
    assert_eq!(
        owner.pending_revocation().fixture("pending remains"),
        Some(request.change.event_id.clone())
    );
    let mut renewed = request.clone();
    renewed.signed_current_head.witness.expires_at = 1000;
    case.resign(&mut renewed);
    assert!(matches!(
        owner.publish_revocation(renewed, 26),
        Err(ArtifactOwnerHostError::IdentityConflict)
    ));
    assert_eq!(files(&case.root.0), before);
    drop(owner);
    let mut owner = case.reopen(30);
    assert!(owner.publish_revocation(request.clone(), 30).is_err());
    let (admission, operation) = case.draft("cannot-bypass-expiry", /*parent*/ None);
    assert_pending(owner.begin_publication(
        operation,
        admission,
        &case.withdrawals,
        &case.registry,
        case.registry.snapshot().head_digest,
        30,
    ));
    assert_eq!(files(&case.root.0), before);
    assert_eq!(
        owner.pending_revocation().fixture("no implicit abort"),
        Some(request.change.event_id)
    );
}

#[test]
fn revoke_retries_recheck_current_writer_lease_and_head_trust() {
    for change in [
        "lease-expiry",
        "head-revocation",
        "head-key",
        "terminal-expiry",
    ] {
        let (mut case, owner) = Case::new("owner-authority");
        drop(owner);
        if change == "lease-expiry" {
            case.lease.expires_at = 25;
            case.lease.signature = case.key.sign(&case.lease.signing_bytes()).to_bytes();
        }
        let mut owner = LearningArtifactOwnerHost::open(
            &case.root.0,
            case.trust.clone(),
            case.lease.clone(),
            20,
        )
        .fixture("actual configured owner");
        case.publish(&owner, "target", /*parent*/ None);
        let mut request = case.request("revoke-target", "target");
        if change == "terminal-expiry" {
            request.signed_current_head.witness.expires_at = 25;
            case.resign(&mut request);
            owner
                .publish_revocation(request.clone(), 20)
                .fixture("completed before expiry");
        } else {
            let (checkpoint, _) = owner.prepare_revocation(&request, 20).fixture("preflight");
            checkpoint.persist(&owner.root).fixture("Prepared");
        }
        let before = files(&case.root.0);
        if matches!(change, "head-revocation" | "head-key") {
            drop(owner);
            let mut changed = case.trust.clone();
            if change == "head-revocation" {
                changed.head_signers[0].revoked_at = Some(25);
            } else {
                changed.head_signers[0].verifying_key =
                    SigningKey::from_bytes(&[9; 32]).verifying_key().to_bytes();
            }
            // Opening the writer alone proves no CURRENT authority. The actual
            // operation must reject the changed trust when it reads/verifies it.
            owner = LearningArtifactOwnerHost::open(&case.root.0, changed, case.lease.clone(), 30)
                .fixture("writer lease remains valid");
        }
        assert!(owner.publish_revocation(request, 30).is_err());
        assert_eq!(files(&case.root.0), before);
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
        let (mut case, mut owner) = Case::new("owner-authority");
        case.publish(&owner, "target", /*parent*/ None);
        let request = case.request("revoke-target", "target");
        owner
            .publish_revocation(request.clone(), 20)
            .fixture("real completed revocation");
        let reader = ArtifactOwnerCurrentReaderV1::open_existing(
            &case.root.0,
            case.trust.clone(),
            request.signed_current_head.clone(),
            20,
        )
        .fixture("independently retained new floor");
        let checkpoint = codec::scan(&case.root.0)
            .fixture("genuine phase chain")
            .into_iter()
            .next()
            .fixture("revocation checkpoint");
        match damage {
            "gap" => {
                let mut missing = checkpoint.clone();
                missing.phase = Phase::RegistryDurable;
                fs::remove_file(missing.path(&case.root.0))
                    .fixture("remove actual intermediate phase");
            }
            "identity" => {
                let mut changed = checkpoint.clone();
                changed.request.change.reason_digest = digest("different reason");
                fs::write(changed.path(&case.root.0), codec::encode(&changed))
                    .fixture("corrupt one phase identity");
            }
            "truncation" => fs::write(checkpoint.path(&case.root.0), b"truncated")
                .fixture("truncate actual checkpoint"),
            "oversize" => fs::write(
                checkpoint.path(&case.root.0),
                vec![b'x'; MAX_SMALL_RECORD_BYTES + 1],
            )
            .fixture("oversized actual checkpoint"),
            "filename" => {
                fs::copy(
                    checkpoint.path(&case.root.0),
                    case.root.0.join("transactions/foreign.revoke-checkpoint"),
                )
                .fixture("misnamed exact checkpoint");
            }
            "old-snapshot" | "new-snapshot" => {
                let receipt = if damage == "old-snapshot" {
                    checkpoint.previous_receipt
                } else {
                    checkpoint.registry_receipt
                };
                let path = case.root.0.join("registries").join(format!(
                    "{}-{}.snapshot",
                    receipt.head_digest, receipt.file_digest
                ));
                let mut bytes = fs::read(&path).fixture("actual canonical snapshot");
                bytes[0] ^= 1;
                fs::write(path, bytes).fixture("physically corrupt snapshot");
            }
            "new-receipt" => {
                // Keep every phase internally consistent, so refusal must come
                // from the shared exact-one-Revoke receipt derivation.
                for phase in [
                    Phase::Prepared,
                    Phase::RegistryDurable,
                    Phase::HeadDurable,
                    Phase::Acknowledged,
                ] {
                    let mut changed = checkpoint.clone();
                    changed.phase = phase;
                    changed.acknowledged_at = if phase == Phase::Acknowledged {
                        checkpoint.acknowledged_at
                    } else {
                        None
                    };
                    changed.registry_receipt.records += 1;
                    fs::write(changed.path(&case.root.0), codec::encode(&changed))
                        .fixture("replace matching forged receipt in all phases");
                }
            }
            "witness" => fs::remove_file(case.root.0.join("witnesses").join(format!(
                "{}-{}.witness",
                request.signed_current_head.witness.generation.get(),
                checkpoint.witness_receipt.witness_digest
            )))
            .fixture("remove actual witness"),
            "rollback" => {
                fs::remove_file(owner.signed_head_record_path(&request.signed_current_head))
                    .fixture("remove actual latest signed head")
            }
            "cross-type" => {
                // Only a rejection control: corrupt an actual ordinary
                // publication checkpoint to point at the real Revoke receipt.
                // Ordinary checkpoints are never positive revocation evidence.
                let mut registration = owner
                    .recover_publication(&id("publish-target"))
                    .fixture("real registration recovery")
                    .fixture("completed registration")
                    .checkpoint;
                registration.registry_receipt = Some(checkpoint.registry_receipt);
                registration.witness_receipt = Some(checkpoint.witness_receipt);
                fs::write(
                    owner.checkpoint_path(&registration.operation_id, registration.phase),
                    encode_checkpoint(&registration),
                )
                .fixture("corrupt ordinary checkpoint with cross-type receipt");
                assert!(matches!(
                    owner.recover_registry_by_head(request.signed_current_head.witness.head_digest),
                    Err(ArtifactOwnerHostError::IdentityConflict)
                ));
            }
            _ => unreachable!("fixed damage cases"),
        }
        let after_damage = files(&case.root.0);
        assert!(reader.current_registry_view(20).is_err());
        assert!(owner.publish_revocation(request, 20).is_err());
        assert_eq!(files(&case.root.0), after_damage);
    }
}
