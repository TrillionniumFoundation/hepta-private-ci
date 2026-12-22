//! Real current-owner changes and outer completion failure/cancellation.
use super::*;

fn foreign_artifact_owner(
    s: &Setup,
) -> (
    publication::PublicationFixture,
    LearningArtifactOwnerService,
) {
    let mut publisher = publication::PublicationFixture::new(id("ridge-trainer"));
    publisher.config.storage_binding = digest("g4-detached-foreign-artifact-storage");
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone()).unwrap();
    let genesis = publisher.parameter_request(
        &owner,
        s.r.pin.artifact.numerical.parent_manifest.manifest.clone(),
        codex_hepta_neuron::encode_cell_head_payload_v1(&fixture::profile().prior_head().unwrap()),
        1,
    );
    owner.publish(genesis).unwrap();
    for (sequence, original) in [(2, &s.r.request), (3, &s.publish)] {
        let request = publisher.parameter_request(
            &owner,
            original.admission.validated_manifest.manifest.clone(),
            original.payload.clone(),
            sequence,
        );
        owner.publish(request).unwrap();
    }
    let view = owner.current_registry_view(50).unwrap();
    owner.revalidate_current_registry_view(&view, 50).unwrap();
    assert_eq!(view.receipt().binding, publisher.config.storage_binding);
    assert_ne!(
        view.receipt().binding,
        s.r.publication.config.storage_binding
    );
    assert_eq!(
        owner.registry().manifest(&s.publish.operation_id),
        s.r.owner.registry().manifest(&s.publish.operation_id)
    );
    (publisher, owner)
}

#[tokio::test]
async fn g4_completion_rejects_changed_sources_epoch_reopen_and_real_artifact_domain() {
    for scenario in [
        "genesis_source",
        "new_original",
        "g3_source",
        "g4_source",
        "expiry",
        "epoch",
        "reopen",
        "foreign_artifact",
    ] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut owner = s.registered(slot).await;
        let version = owner.version().unwrap();
        let registration = owner.registration_identity().clone();
        let (input, g4_source, _) = prepared(&s, &mut owner).await;
        let foreign = (scenario == "foreign_artifact").then(|| foreign_artifact_owner(&s));
        let task = owner
            .prepare_detached_readout_g4_fit_v1(
                &version,
                id("g4-reject-current-change"),
                input,
                &s.r.owner,
                budget(),
                50,
            )
            .await
            .unwrap();
        let (future, release, observer) = running(task.compute(), G4_PHASE).await;
        match scenario {
            "genesis_source" | "new_original" | "g3_source" | "g4_source" => {
                let source = match scenario {
                    "genesis_source" => &s.r.current,
                    "new_original" => &s.original4,
                    "g3_source" => &s.g3_source,
                    _ => &g4_source,
                };
                s.r.store
                    .revoke_shared_experience(&s.r.memory_owner, source)
                    .await
                    .unwrap();
            }
            "epoch" => {
                owner.advance_epoch(&version, &s.r.owner, 50).await.unwrap();
            }
            "reopen" => {
                drop(owner);
                owner = reopen(&s, &registration).await;
            }
            _ => {}
        }
        drop(release);
        let computed = future.await.unwrap();
        observer.phase.assert_observed();
        let current = owner.version().unwrap();
        let history = owner.history();
        let registry = s.r.owner.registry().snapshot();
        let result = owner
            .complete_detached_readout_g4_fit_v1(
                &current,
                computed,
                foreign.as_ref().map_or(&s.r.owner, |(_, actual)| actual),
                if scenario == "expiry" { 61 } else { 50 },
            )
            .await;
        assert!(result.is_err(), "{scenario}");
        if matches!(
            scenario,
            "genesis_source" | "new_original" | "g3_source" | "g4_source" | "expiry"
        ) {
            assert!(
                owner.version().is_err(),
                "{scenario} must close the consumer"
            );
        }
        assert_eq!(owner.history(), history);
        assert_eq!(s.r.owner.registry().snapshot(), registry);
        assert!(
            owner
                .adoption_receipt(&id("g4-target-parent-adoption"))
                .is_some()
        );
    }
}

#[tokio::test]
async fn g4_outer_cancel_after_successful_inner_revalidation_closes_the_consumer() {
    for completing in [false, true] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut owner = s.registered(slot).await;
        let version = owner.version().unwrap();
        let (input, _, _) = prepared(&s, &mut owner).await;
        let mut input = Some(input);
        let computed = if completing {
            Some(
                owner
                    .prepare_detached_readout_g4_fit_v1(
                        &version,
                        id("g4-late-cancel"),
                        input.take().unwrap(),
                        &s.r.owner,
                        budget(),
                        50,
                    )
                    .await
                    .unwrap()
                    .compute()
                    .await
                    .unwrap(),
            )
        } else {
            None
        };
        let history = owner.history();
        // This outer observation starts only after inner C7B revalidation
        // succeeded and returned its actual g3 consumer.
        let observer = WorkerPhaseObserver::new("hepta.ridge.g4.detached.current");
        let release = observer.release_guard();
        {
            let future = async {
                if let Some(computed) = computed {
                    owner
                        .complete_detached_readout_g4_fit_v1(&version, computed, &s.r.owner, 50)
                        .await
                        .map(|_| ())
                } else {
                    owner
                        .prepare_detached_readout_g4_fit_v1(
                            &version,
                            id("g4-late-cancel"),
                            input.take().unwrap(),
                            &s.r.owner,
                            budget(),
                            50,
                        )
                        .await
                        .map(|_| ())
                }
            }
            .with_subscriber(observer.subscriber());
            tokio::pin!(future);
            tokio::select! {
                biased;
                _ = observer.notify.notified() => {},
                result = &mut future => panic!("must cancel in the real outer owner observation: {}", result.is_ok()),
            }
        }
        observer.assert_observed();
        drop(release);
        assert!(owner.version().is_err());
        assert_eq!(owner.history(), history);
        assert_eq!(s.r.owner.registry().records().len(), 3);
    }
}

#[tokio::test]
async fn g4_original_deadline_covers_late_owner_error_and_held_computed_result() {
    for held_result in [false, true] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut owner = s.registered(slot).await;
        let version = owner.version().unwrap();
        let (input, _, _) = prepared(&s, &mut owner).await;
        let history = owner.history();
        let mut short = budget();
        short.maximum_elapsed_micros = 2_000_000;
        if held_result {
            let task = owner
                .prepare_detached_readout_g4_fit_v1(
                    &version,
                    id("g4-held-result"),
                    input,
                    &s.r.owner,
                    short,
                    50,
                )
                .await
                .unwrap();
            let computed = task.compute().await.unwrap();
            tokio::time::sleep(Duration::from_millis(2100)).await;
            assert!(matches!(
                owner
                    .complete_detached_readout_g4_fit_v1(&version, computed, &s.r.owner, 51,)
                    .await,
                Err(RegisteredRidgeReadoutErrorV1::Fit(
                    RidgeReadoutFitErrorV1::Deadline
                ))
            ));
            assert_eq!(
                owner.version().unwrap(),
                version,
                "expired result does not replace a healthy model"
            );
        } else {
            let observer = WorkerPhaseObserver::new("hepta.ridge.g4.detached.current");
            let release = observer.release_guard();
            let result = {
                let future = owner
                    .prepare_detached_readout_g4_fit_v1(
                        &version,
                        id("g4-late-deadline"),
                        input,
                        &s.r.owner,
                        short,
                        50,
                    )
                    .with_subscriber(observer.subscriber());
                tokio::pin!(future);
                tokio::select! {
                    biased;
                    _ = observer.notify.notified() => {},
                    result = &mut future => panic!("must enter actual outer current owner read: {}", result.is_ok()),
                }
                tokio::time::sleep(Duration::from_millis(2100)).await;
                observer.assert_observed();
                drop(release);
                future.await
            };
            assert!(matches!(
                result,
                Err(RegisteredRidgeReadoutErrorV1::Fit(
                    RidgeReadoutFitErrorV1::Deadline
                ))
            ));
            assert!(
                owner.version().is_err(),
                "outer deadline error closes the restored g3"
            );
        }
        assert_eq!(owner.history(), history);
        assert_eq!(s.r.owner.registry().records().len(), 3);
    }
}
