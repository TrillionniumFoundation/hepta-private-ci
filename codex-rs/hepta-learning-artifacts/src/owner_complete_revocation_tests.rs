//! Current V2 revocation remains distinct under complete admission provenance.

use super::*;
use pretty_assertions::assert_eq;

pub(super) fn published_complete() -> (
    TestDir,
    LearningArtifactOwnerServiceConfigV1,
    LearningArtifactOwnerService,
    LearningArtifactRevokeRequestV1,
) {
    let directory = TestDir::new();
    let key = key();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope());
    let scope_digest = withdrawals.scope_digest().fixture("scope");
    let config = LearningArtifactOwnerServiceConfigV1 {
        root: directory.root.clone(),
        trust: trust(&key, scope_digest),
        writer_lease: lease(&key, scope_digest),
        required_current_head: None,
        withdrawal_registry: withdrawals.clone(),
        storage_binding: digest("binding"),
        now: 20,
    };
    let mut service =
        LearningArtifactOwnerService::open_with_complete_provenance(config.clone()).fixture("open");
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
    let change = StateChange {
        event_id: id("withdraw-candidate"),
        artifact_id: id("candidate"),
        evaluator_id: id("owner-authority"),
        reason_digest: digest("withdrawal decision"),
    };
    let predecessor = staged.snapshot().head_digest;
    staged
        .append(crate::ArtifactEvent::Revoke(change.clone()))
        .fixture("revoke preview");
    let mut signed = request.signed_current_head;
    signed.witness.generation = Generation::new(/*value*/ 2).fixture("generation");
    signed.witness.predecessor_head_digest = predecessor;
    signed.witness.head_digest = staged.snapshot().head_digest;
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    let revoke = LearningArtifactRevokeRequestV1 {
        operation_id: change.event_id.clone(),
        change,
        signed_current_head: signed,
        expected_registry_predecessor_head: predecessor,
        now: 20,
    };
    (directory, config, service, revoke)
}

#[test]
fn complete_profile_named_revoke_is_durable_idempotent_and_restart_retains_independent_signed_head()
{
    let (_directory, mut config, mut service, request) = published_complete();
    let receipt = service.revoke(request.clone()).fixture("revoke");
    assert_eq!(
        service.registry().state(&request.change.artifact_id),
        Some(ArtifactState::Revoked)
    );
    assert!(!service.registry().is_eligible(&request.change.artifact_id));
    assert_eq!(
        service.revoke(request.clone()).fixture("exact retry"),
        receipt
    );
    config.required_current_head = Some(request.signed_current_head.clone());
    drop(service);
    let mut reopened = LearningArtifactOwnerService::open_with_complete_provenance(config)
        .fixture("anchored reopen");
    assert_eq!(
        reopened.revoke(request.clone()).fixture("restart retry"),
        receipt
    );
    assert_eq!(
        reopened.registry().state(&request.change.artifact_id),
        Some(ArtifactState::Revoked)
    );
    assert!(reopened.current_registry_view(/*now*/ 20).is_ok());
}

#[test]
fn complete_profile_revocation_reopens_each_durable_crash_cut_without_unfencing_unrelated_work() {
    for phase in [
        ArtifactPublicationPhaseV1::Prepared,
        ArtifactPublicationPhaseV1::RegistryDurable,
        ArtifactPublicationPhaseV1::WitnessDurable,
        ArtifactPublicationPhaseV1::Acknowledged,
    ] {
        let (_directory, mut config, mut service, request) = published_complete();
        *service
            .host
            .revocation_checkpoint_sync_fault
            .lock()
            .fixture("fault lock") = Some(phase);
        assert!(matches!(
            service.revoke(request.clone()),
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::Indeterminate
            ))
        ));
        assert!(service.current_registry_view(/*now*/ 20).is_err());
        let observed = service
            .host
            .discover_current_head(/*now*/ 20)
            .fixture("observed current")
            .fixture("current");
        config.required_current_head = Some(observed.signed);
        drop(service);
        let mut reopened = LearningArtifactOwnerService::open_with_complete_provenance(config)
            .fixture("reopen crash cut");
        if phase != ArtifactPublicationPhaseV1::Acknowledged {
            assert_eq!(reopened.recovery_required(), Some(&request.operation_id));
            assert!(reopened.current_registry_view(/*now*/ 20).is_err());
        }
        let receipt = reopened
            .revoke(request.clone())
            .fixture("exact recovered revoke");
        assert_eq!(
            reopened.registry().state(&request.change.artifact_id),
            Some(ArtifactState::Revoked)
        );
        assert_eq!(
            reopened.registry().snapshot().head_digest,
            receipt.registry_head_digest
        );
        assert!(reopened.current_registry_view(/*now*/ 20).is_ok());
    }
}

#[test]
fn complete_profile_acknowledged_revocation_does_not_supply_a_publication_receipt() {
    let (_directory, _config, mut service, request) = published_complete();
    service.revoke(request.clone()).fixture("revoke");
    assert!(matches!(
        service.read_original_publication(&request.operation_id),
        Err(LearningArtifactOwnerServiceError::CheckpointShape)
    ));
    assert!(service.recovery_required().is_none());
}
