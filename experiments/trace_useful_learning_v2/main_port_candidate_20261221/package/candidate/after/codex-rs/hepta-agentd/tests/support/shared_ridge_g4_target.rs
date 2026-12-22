//! Actual owner boundary for a g4 request description; this suite does not fit g4.
use super::*;
use codex_hepta_agentd::RegisteredRidgeReadoutOwnerV1;
use tracing::instrument::WithSubscriber;

async fn register<'a>(r: &'a Ready, slot: RidgeReadoutSlotV1) -> RegisteredRidgeReadoutOwnerV1<'a> {
    r.host
        .register_ridge_readout_owner_v1(
            slot,
            &r.experiment.owner,
            native::selector(&r.publication.config.trust, native::selector_key()),
            &r.owner,
            50,
        )
        .await
        .unwrap()
}

async fn adopt(
    r: &Ready,
    files: &Files,
    identity: &SharedRidgeReadoutRestoreIdentityV3,
    publish: &LearningArtifactPublishRequestV1,
    registered: &mut RegisteredRidgeReadoutOwnerV1<'_>,
) {
    registered
        .adopt_g3_v1(
            &registered.version().unwrap(),
            id("g4-target-parent-adoption"),
            cold(r, files, identity, publish).await,
            native::selection(r, publish),
            &r.owner,
            50,
        )
        .await
        .unwrap();
}

#[tokio::test]
async fn g4_target_requires_actual_g3_and_preserves_scope_across_tail_epoch_and_reopen() {
    let mut r = Ready::new(500).await;
    let files = Files::new();
    let (slot, identity, publish, _) = published(&mut r, &files).await;
    let mut registered = register(&r, slot).await;
    let g2 = registered.version().unwrap();
    let history = registered.history();
    assert!(matches!(
        registered.ridge_g4_target_v1(&g2, &r.owner, 50).await,
        Err(RegisteredRidgeReadoutErrorV1::Binding(
            "g4 target requires actual adopted g3"
        ))
    ));
    assert_eq!(registered.version().unwrap(), g2);
    assert_eq!(registered.history(), history);
    adopt(&r, &files, &identity, &publish, &mut registered).await;
    let g3 = registered.version().unwrap();
    let bootstrap = registered.registration_identity().clone();
    let history = registered.history();
    let registry = r.owner.registry().snapshot();
    let ledger = r.experiment.owner.witness_frontier().unwrap();
    let target = registered
        .ridge_g4_target_v1(&g3, &r.owner, 50)
        .await
        .unwrap();
    assert_eq!(target.successor_generation(), 4);
    assert_eq!(target.parent_head_digest(), g3.head_digest());
    assert_eq!(target.parent_artifact_id(), &publish.operation_id);
    assert_eq!(
        target.parent_manifest_digest(),
        publish.admission.validated_manifest.manifest_digest
    );
    assert_eq!(target.namespace_digest(), bootstrap.namespace_digest);
    assert!(
        target
            .parameter_scope()
            .starts_with("hepta.ridge.fixed-anchor.g3g4.v3:")
    );
    assert!(target.parameter_scope().len() <= 128);
    assert_ne!(
        target.parameter_scope(),
        fixture::profile().parameter_scope().unwrap()
    );
    assert_eq!(registered.history(), history);
    assert_eq!(r.owner.registry().snapshot(), registry);
    assert_eq!(r.experiment.owner.witness_frontier().unwrap(), ledger);
    registered
        .execute_v1(
            &g3,
            id("g4-target-tail-call"),
            id("g4-target-tail-query"),
            &[0, 0, 0],
            &r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(
        registered
            .ridge_g4_target_v1(&g3, &r.owner, 50)
            .await
            .unwrap(),
        target
    );
    let advanced = registered.advance_epoch(&g3, &r.owner, 50).await.unwrap();
    assert!(matches!(
        registered.ridge_g4_target_v1(&g3, &r.owner, 50).await,
        Err(RegisteredRidgeReadoutErrorV1::Readout(
            RidgeReadoutErrorV1::Conflict
        ))
    ));
    assert_eq!(registered.version().unwrap(), advanced);
    assert_eq!(
        registered
            .ridge_g4_target_v1(&advanced, &r.owner, 50)
            .await
            .unwrap(),
        target
    );
    drop(registered);
    let mut reopened = r
        .host
        .reopen_registered_ridge_readout_g3_v1(
            &bootstrap,
            cold(&r, &files, &identity, &publish).await,
            files.handles(),
            &r.experiment.owner,
            native::selector(&r.publication.config.trust, native::selector_key()),
            &r.owner,
            50,
        )
        .await
        .unwrap();
    let current = reopened.version().unwrap();
    assert!(current.epoch() > advanced.epoch());
    assert_eq!(
        reopened
            .ridge_g4_target_v1(&current, &r.owner, 50)
            .await
            .unwrap(),
        target
    );
}

#[tokio::test]
async fn g4_target_rechecks_old_new_and_expired_sources_without_erasing_adoption() {
    for scenario in ["old", "new", "expiry"] {
        let mut r = Ready::new(60).await;
        let files = Files::new();
        let (slot, identity, publish, new_source) = published(&mut r, &files).await;
        let mut registered = register(&r, slot).await;
        adopt(&r, &files, &identity, &publish, &mut registered).await;
        let version = registered.version().unwrap();
        registered
            .ridge_g4_target_v1(&version, &r.owner, 50)
            .await
            .unwrap();
        let history = registered.history();
        let receipt = registered.adoption_receipt(&id("g4-target-parent-adoption"));
        if scenario != "expiry" {
            r.store
                .revoke_shared_experience(
                    &r.memory_owner,
                    if scenario == "old" {
                        &r.current
                    } else {
                        &new_source
                    },
                )
                .await
                .unwrap();
        }
        assert!(
            registered
                .ridge_g4_target_v1(
                    &version,
                    &r.owner,
                    if scenario == "expiry" { 61 } else { 50 },
                )
                .await
                .is_err(),
            "{scenario}"
        );
        assert!(registered.version().is_err(), "{scenario}");
        assert_eq!(registered.history(), history);
        assert_eq!(
            registered.adoption_receipt(&id("g4-target-parent-adoption")),
            receipt
        );
        assert!(receipt.is_some());
    }
}

#[tokio::test]
async fn g4_target_binds_actual_namespace_and_rejects_another_actual_artifact_owner() {
    let mut targets = Vec::new();
    for _ in 0..2 {
        let mut r = Ready::new(500).await;
        let files = Files::new();
        let (slot, identity, publish, _) = published(&mut r, &files).await;
        let mut registered = register(&r, slot).await;
        adopt(&r, &files, &identity, &publish, &mut registered).await;
        let version = registered.version().unwrap();
        targets.push(
            registered
                .ridge_g4_target_v1(&version, &r.owner, 50)
                .await
                .unwrap(),
        );
        let history = registered.history();
        let mut foreign = publication::PublicationFixture::new(id("ridge-trainer"));
        foreign.config.storage_binding = digest("g4-target-foreign-storage");
        let mut owner = LearningArtifactOwnerService::open(foreign.config.clone()).unwrap();
        // The foreign binding has the same actual g1/g2/g3 artifacts and
        // a signed current head; missing artifacts cannot explain rejection.
        for (sequence, manifest, payload) in [
            (
                1,
                r.pin.artifact.numerical.parent_manifest.manifest.clone(),
                encode_cell_head_payload_v1(&fixture::profile().prior_head().unwrap()),
            ),
            (
                2,
                r.request.admission.validated_manifest.manifest.clone(),
                r.request.payload.clone(),
            ),
            (
                3,
                publish.admission.validated_manifest.manifest.clone(),
                publish.payload.clone(),
            ),
        ] {
            let request = foreign.parameter_request(&owner, manifest, payload, sequence);
            owner.publish(request).unwrap();
        }
        assert_eq!(owner.registry().records().len(), 3);
        let current = owner.current_registry_view(50).unwrap();
        owner
            .revalidate_current_registry_view(&current, 50)
            .unwrap();
        assert_ne!(
            current.receipt().binding,
            registered.registration_identity().artifact_storage_binding
        );
        assert!(matches!(
            registered.ridge_g4_target_v1(&version, &owner, 50).await,
            Err(RegisteredRidgeReadoutErrorV1::Binding(
                "registered current native owner"
            ))
        ));
        assert!(registered.version().is_err());
        assert_eq!(registered.history(), history);
    }
    assert_eq!(
        targets[0].parent_head_digest(),
        targets[1].parent_head_digest()
    );
    assert_ne!(targets[0].namespace_digest(), targets[1].namespace_digest());
    assert_ne!(targets[0].digest(), targets[1].digest());
}

#[tokio::test]
async fn g4_target_actual_source_future_cancellation_closes_but_unpolled_future_does_not() {
    let mut r = Ready::new(500).await;
    let files = Files::new();
    let (slot, identity, publish, _) = published(&mut r, &files).await;
    let mut registered = register(&r, slot).await;
    adopt(&r, &files, &identity, &publish, &mut registered).await;
    let version = registered.version().unwrap();
    let history = registered.history();
    drop(registered.ridge_g4_target_v1(&version, &r.owner, 50));
    assert_eq!(registered.version().unwrap(), version);
    assert_eq!(registered.history(), history);
    let observer = WorkerPhaseObserver::new("hepta.ridge.descendant.authorized_source");
    let release = observer.release_guard();
    {
        let future = registered
            .ridge_g4_target_v1(&version, &r.owner, 50)
            .with_subscriber(observer.subscriber());
        tokio::pin!(future);
        tokio::select! {
            biased;
            _ = observer.notify.notified() => {},
            result = &mut future => panic!("real source phase must be reached: {}", result.is_ok()),
        }
    }
    observer.assert_observed();
    drop(release);
    assert!(registered.version().is_err());
    assert_eq!(registered.history(), history);
    assert!(
        registered
            .adoption_receipt(&id("g4-target-parent-adoption"))
            .is_some()
    );
}

#[path = "shared_ridge_g4_sources.rs"]
mod source_admission;
