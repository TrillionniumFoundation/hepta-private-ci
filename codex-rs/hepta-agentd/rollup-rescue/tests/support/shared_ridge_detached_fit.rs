//! Real registered owner overlap, source rejection and cancellation controls.
use super::*;
use codex_hepta_agentd::ComputedRidgeReadoutFitV1;
use codex_hepta_agentd::DetachedRidgeReadoutFitV1;
use codex_hepta_agentd::RidgeReadoutFitErrorV1;
use std::future::Future;
use std::pin::Pin;
use std::time::Duration;
use tracing::instrument::WithSubscriber;
use tracing_subscriber::prelude::*;

type Computing =
    Pin<Box<dyn Future<Output = Result<ComputedRidgeReadoutFitV1, RidgeReadoutFitErrorV1>>>>;
#[derive(Clone)]
struct ComputeObserver {
    phase: WorkerPhaseObserver,
    exited: Arc<tokio::sync::Notify>,
}
impl<S> tracing_subscriber::Layer<S> for ComputeObserver
where
    S: tracing::Subscriber + for<'a> tracing_subscriber::registry::LookupSpan<'a>,
{
    fn on_enter(&self, id: &tracing::span::Id, context: tracing_subscriber::layer::Context<'_, S>) {
        self.phase.on_enter(id, context);
    }
    fn on_exit(&self, id: &tracing::span::Id, context: tracing_subscriber::layer::Context<'_, S>) {
        if context
            .metadata(id)
            .is_some_and(|m| m.name() == "hepta.ridge.detached.compute")
        {
            self.exited.notify_one();
        }
    }
}
async fn running(
    work: DetachedRidgeReadoutFitV1,
) -> (Computing, WorkerPhaseRelease, ComputeObserver) {
    let observer = ComputeObserver {
        phase: WorkerPhaseObserver::new("hepta.ridge.detached.compute"),
        exited: Arc::new(tokio::sync::Notify::new()),
    };
    let release = observer.phase.release_guard();
    let mut future: Computing = Box::pin(
        work.compute()
            .with_subscriber(tracing_subscriber::registry().with(observer.clone())),
    );
    tokio::select! {
        biased;
        _ = observer.phase.notify.notified() => {},
        result = &mut future => panic!("real worker must enter before release: {}", result.is_ok()),
    }
    observer.phase.assert_observed();
    (future, release, observer)
}
fn budget() -> RidgeReadoutFitBudgetV1 {
    RidgeReadoutFitBudgetV1 {
        maximum_elapsed_micros: 60_000_000,
        maximum_numeric_working_bytes: 2 << 20,
    }
}
async fn slot(r: &Ready, files: &Files, parent: CurrentPublishedRidgeParent) -> RidgeReadoutSlotV1 {
    r.host
        .open_ridge_readout_slot_v1(
            id("g3-publication-slot"),
            parent,
            files.handles(),
            &r.experiment.owner,
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap()
}
async fn three_rows(
    r: &mut Ready,
) -> (
    CurrentPublishedRidgeParent,
    DescendantRidgeReplayHostV2,
    PreparedDescendantRidgeInputV2,
) {
    let mut content = fixture::content();
    r.append_equal_decision("detached-third", &mut content);
    let (original, _) = r.wrapper("detached-three-wrapper", &content).await;
    let dataset = freeze(&r.experiment.owner, "detached-three-dataset");
    let mut parent = r.parent().await;
    let state = r
        .host
        .prepare_fixed_anchor_ridge_state_v1(
            &mut parent,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&original, dataset.clone())],
            /*now*/ 50,
        )
        .await
        .unwrap();
    let descendant = r
        .host
        .ridge_descendant_target_v2(&mut parent, &r.experiment.owner, &r.owner, /*now*/ 50)
        .await
        .unwrap();
    let source = grant(r, &original, &descendant).await;
    let prepared = descendant
        .prepare_descendant_ridge_sources_v2(
            state,
            &mut parent,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&source, dataset)],
            /*now*/ 50,
        )
        .await
        .unwrap();
    (parent, descendant, prepared)
}

#[tokio::test]
async fn entered_detached_worker_allows_actual_execute_then_publish_and_adopt_g3() {
    let mut r = Ready::new(/*parent_expires_at*/ 500).await;
    let files = Files::new();
    let (parent, descendant, prepared) = three_rows(&mut r).await;
    let raw = slot(&r, &files, parent).await;
    let mut registered = r
        .host
        .register_ridge_readout_owner_v1(
            raw,
            &r.experiment.owner,
            native::selector(&r.publication.config.trust, native::selector_key()),
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    let version = registered.version().unwrap();
    let original_history = registered.history();
    let work = registered
        .prepare_detached_descendant_readout_fit_v1(
            &version,
            id("detached-real-g3"),
            &descendant,
            prepared,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    let (future, release, observer) = running(work).await;
    let during = registered
        .execute_v1(
            &version,
            id("detached-overlap-call"),
            id("detached-overlap-query"),
            &[-fixture::Q, 0, 0],
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert_eq!(registered.version().unwrap(), version);
    assert_ne!(registered.history(), original_history);
    drop(release);
    let computed = future.await.unwrap();
    observer.phase.assert_observed();
    let fitted = registered
        .complete_detached_descendant_readout_fit_v1(
            &version,
            computed,
            &descendant,
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert!(fitted.has_action_change());
    assert_eq!(fitted.binding().input.member_count, 3);
    assert!(
        fitted.cost().numeric_elapsed_micros <= fitted.cost().validated_operation_elapsed_micros
    );
    let SharedRidgeReadoutBuildOutcomeV3::Candidate(mut candidate) = registered
        .build_descendant_readout_artifact_v3(
            &version,
            fitted,
            &descendant,
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap()
    else {
        panic!("actual added row changes the head");
    };
    saved::staged(&files.root.path().join("g2.restore"), |file| {
        write_shared_ridge_restore_v1(file, &r.pin, &r.request).unwrap()
    });
    let publish = request(&r, &candidate);
    let identity = saved::staged(&files.root.path().join("g3.restore"), |file| {
        write_shared_ridge_readout_restore_v3(file, &candidate, &publish).unwrap()
    });
    let receipt = registered
        .publish_descendant_readout_artifact_v3(
            &version,
            &mut candidate,
            &descendant,
            &mut r.owner,
            publish.clone(),
        )
        .await
        .unwrap();
    assert_eq!(
        candidate.publication_history(&r.owner, &publish).unwrap(),
        Some(receipt)
    );
    assert_eq!(
        registered.version().unwrap(),
        version,
        "publication is not adoption"
    );
    registered
        .adopt_g3_v1(
            &version,
            id("detached-real-adoption"),
            cold(&r, &files, &identity, &publish).await,
            native::selection(&r, &publish),
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    let g3 = registered.version().unwrap();
    let after = registered
        .execute_v1(
            &g3,
            id("detached-after-adopt"),
            id("detached-after-query"),
            &[-fixture::Q, 0, 0],
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert_ne!(
        after.output.action_logits_q24,
        during.output.action_logits_q24
    );
    assert_eq!(after.output.head_digest, g3.head_digest());
}

#[tokio::test]
async fn cancelled_started_worker_keeps_quota_until_exit_and_no_change_keeps_members() {
    let r = Ready::new(/*parent_expires_at*/ 500).await;
    let files = Files::new();
    let (parent, descendant, prepared, _) = authorized(&r).await;
    let snapshot = prepared.snapshot().unwrap().clone();
    let raw = slot(&r, &files, parent).await;
    let mut registered = r
        .host
        .register_ridge_readout_owner_v1(
            raw,
            &r.experiment.owner,
            native::selector(&r.publication.config.trust, native::selector_key()),
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    let version = registered.version().unwrap();
    let work = registered
        .prepare_detached_descendant_readout_fit_v1(
            &version,
            id("detached-cancelled"),
            &descendant,
            prepared,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    let (future, release, observer) = running(work).await;
    drop(future); // The actual worker already entered, rather than only queued.
    for legacy in [false, true] {
        let (_, same, prepared, _) = authorized(&r).await;
        let result = if legacy {
            registered
                .fit_descendant_readout_v1(
                    &version,
                    id("busy-legacy"),
                    &same,
                    prepared,
                    &r.owner,
                    budget(),
                    /*now*/ 50,
                )
                .await
                .map(|_| ())
        } else {
            registered
                .prepare_detached_descendant_readout_fit_v1(
                    &version,
                    id("busy-detached"),
                    &same,
                    prepared,
                    &r.owner,
                    budget(),
                    /*now*/ 50,
                )
                .await
                .map(|_| ())
        };
        assert!(matches!(
            result,
            Err(RegisteredRidgeReadoutErrorV1::Fit(
                RidgeReadoutFitErrorV1::Busy
            ))
        ));
    }
    registered
        .execute_v1(
            &version,
            id("cancelled-fit-live-call"),
            id("cancelled-fit-live-query"),
            &[0, 0, 0],
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert_eq!(r.owner.registry().records().len(), 2);
    drop(release);
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), observer.exited.notified())
        .await
        .unwrap();
    observer.phase.assert_observed();
    let (_, same, prepared, _) = authorized(&r).await;
    let work = registered
        .prepare_detached_descendant_readout_fit_v1(
            &version,
            id("after-cancel-no-change"),
            &same,
            prepared,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    let fitted = registered
        .complete_detached_descendant_readout_fit_v1(
            &version,
            work.compute().await.unwrap(),
            &same,
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    let SharedRidgeReadoutBuildOutcomeV3::NoParameterChange(retained) = registered
        .build_descendant_readout_artifact_v3(&version, fitted, &same, &r.owner, /*now*/ 50)
        .await
        .unwrap()
    else {
        panic!("same rows have the same action optimum");
    };
    assert_eq!(
        retained
            .into_fixed_anchor_state()
            .unwrap()
            .snapshot()
            .unwrap(),
        &snapshot
    );
    assert_eq!(registered.version().unwrap(), version);
}

#[tokio::test]
async fn detached_completion_rejects_changed_sources_epoch_reopen_and_real_owner() {
    for scenario in [
        "old",
        "new",
        "epoch",
        "reopen",
        "foreign_owner",
        "foreign_slot",
    ] {
        let r = Ready::new(/*parent_expires_at*/ 500).await;
        let files = Files::new();
        let other_files = Files::new();
        let (parent, descendant, prepared, new_source) = authorized(&r).await;
        let raw = slot(&r, &files, parent).await;
        let mut registered = r
            .host
            .register_ridge_readout_owner_v1(
                raw,
                &r.experiment.owner,
                native::selector(&r.publication.config.trust, native::selector_key()),
                &r.owner,
                /*now*/ 50,
            )
            .await
            .unwrap();
        // A different directory with the same trusted storage identity is
        // not a foreign owner. Publish the same models under an actual,
        // independently configured and verified different storage binding.
        let foreign = if scenario == "foreign_owner" {
            let mut publisher = publication::PublicationFixture::new(id("ridge-trainer"));
            publisher.config.storage_binding = digest("detached-foreign-artifact-storage");
            let mut owner = LearningArtifactOwnerService::open(publisher.config.clone()).unwrap();
            let genesis = publisher.parameter_request(
                &owner,
                r.pin.artifact.numerical.parent_manifest.manifest.clone(),
                codex_hepta_neuron::encode_cell_head_payload_v1(
                    &fixture::profile().prior_head().unwrap(),
                ),
                /*sequence*/ 1,
            );
            owner.publish(genesis).unwrap();
            let parent = publisher.parameter_request(
                &owner,
                r.request.admission.validated_manifest.manifest.clone(),
                r.request.payload.clone(),
                /*sequence*/ 2,
            );
            owner.publish(parent).unwrap();
            let view = owner.current_registry_view(/*now*/ 50).unwrap();
            owner
                .revalidate_current_registry_view(&view, /*now*/ 50)
                .unwrap();
            assert_eq!(view.receipt().binding, publisher.config.storage_binding);
            assert_ne!(
                view.receipt().binding,
                registered.registration_identity().artifact_storage_binding
            );
            assert_eq!(
                owner.registry().manifest(&r.request.operation_id),
                r.owner.registry().manifest(&r.request.operation_id)
            );
            Some((publisher, owner))
        } else {
            None
        };
        let original = registered.registration_identity().clone();
        let version = registered.version().unwrap();
        let work = registered
            .prepare_detached_descendant_readout_fit_v1(
                &version,
                id("detached-stale"),
                &descendant,
                prepared,
                &r.owner,
                budget(),
                /*now*/ 50,
            )
            .await
            .unwrap();
        let (future, release, observer) = running(work).await;
        match scenario {
            "old" | "new" => {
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
            "epoch" => {
                registered
                    .advance_epoch(&version, &r.owner, /*now*/ 50)
                    .await
                    .unwrap();
            }
            "reopen" => {
                drop(registered);
                registered = r
                    .host
                    .reopen_registered_ridge_readout_g2_v1(
                        &original,
                        r.parent().await,
                        files.handles(),
                        &r.experiment.owner,
                        native::selector(&r.publication.config.trust, native::selector_key()),
                        &r.owner,
                        /*now*/ 50,
                    )
                    .await
                    .unwrap();
            }
            "foreign_slot" => {
                let raw = slot(&r, &other_files, r.parent().await).await;
                registered = r
                    .host
                    .register_ridge_readout_owner_v1(
                        raw,
                        &r.experiment.owner,
                        native::selector(&r.publication.config.trust, native::selector_key()),
                        &r.owner,
                        /*now*/ 50,
                    )
                    .await
                    .unwrap();
            }
            "foreign_owner" => {}
            _ => unreachable!(),
        }
        drop(release);
        let computed = future.await.unwrap();
        observer.phase.assert_observed();
        let history = registered.history();
        let current = registered.version().unwrap();
        let result = registered
            .complete_detached_descendant_readout_fit_v1(
                &current,
                computed,
                &descendant,
                foreign.as_ref().map_or(&r.owner, |(_, owner)| owner),
                /*now*/ 50,
            )
            .await;
        assert!(result.is_err(), "{scenario}");
        assert_eq!(registered.history(), history);
        assert_eq!(r.owner.registry().records().len(), 2);
        if matches!(scenario, "old" | "new" | "foreign_owner") {
            assert!(registered.version().is_err());
        }
    }
}

#[tokio::test]
async fn actual_g3_adoption_while_worker_pending_invalidates_old_completion() {
    let mut r = Ready::new(/*parent_expires_at*/ 500).await;
    let files = Files::new();
    let (raw, identity, publish, _) = published(&mut r, &files).await;
    let (_, descendant, prepared, _) = authorized(&r).await;
    let mut registered = r
        .host
        .register_ridge_readout_owner_v1(
            raw,
            &r.experiment.owner,
            native::selector(&r.publication.config.trust, native::selector_key()),
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    let version = registered.version().unwrap();
    let work = registered
        .prepare_detached_descendant_readout_fit_v1(
            &version,
            id("detached-before-other-adopt"),
            &descendant,
            prepared,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    let (future, release, observer) = running(work).await;
    registered
        .adopt_g3_v1(
            &version,
            id("other-real-adoption"),
            cold(&r, &files, &identity, &publish).await,
            native::selection(&r, &publish),
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    let current = registered.version().unwrap();
    let history = registered.history();
    drop(release);
    let computed = future.await.unwrap();
    observer.phase.assert_observed();
    assert!(matches!(
        registered
            .complete_detached_descendant_readout_fit_v1(
                &current,
                computed,
                &descendant,
                &r.owner,
                /*now*/ 50,
            )
            .await,
        Err(RegisteredRidgeReadoutErrorV1::RetiredG2)
    ));
    assert_eq!(registered.version().unwrap(), current);
    assert_eq!(registered.history(), history);
}

#[tokio::test]
async fn detached_prepare_and_complete_cancellation_close_without_new_history() {
    for complete in [false, true] {
        let r = Ready::new(/*parent_expires_at*/ 500).await;
        let files = Files::new();
        let (parent, descendant, prepared, _) = authorized(&r).await;
        let raw = slot(&r, &files, parent).await;
        let mut registered = r
            .host
            .register_ridge_readout_owner_v1(
                raw,
                &r.experiment.owner,
                native::selector(&r.publication.config.trust, native::selector_key()),
                &r.owner,
                /*now*/ 50,
            )
            .await
            .unwrap();
        let version = registered.version().unwrap();
        let mut prepared = Some(prepared);
        let mut computed = if complete {
            Some(
                registered
                    .prepare_detached_descendant_readout_fit_v1(
                        &version,
                        id("cancel-complete"),
                        &descendant,
                        prepared.take().unwrap(),
                        &r.owner,
                        budget(),
                        /*now*/ 50,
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
        let history = registered.history();
        let observer = WorkerPhaseObserver::new("hepta.ridge.descendant.authorized_source");
        let release = observer.release_guard();
        {
            let future = async {
                if complete {
                    registered
                        .complete_detached_descendant_readout_fit_v1(
                            &version,
                            computed.take().unwrap(),
                            &descendant,
                            &r.owner,
                            /*now*/ 50,
                        )
                        .await
                        .map(|_| ())
                } else {
                    registered
                        .prepare_detached_descendant_readout_fit_v1(
                            &version,
                            id("cancel-prepare"),
                            &descendant,
                            prepared.take().unwrap(),
                            &r.owner,
                            budget(),
                            /*now*/ 50,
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
                result = &mut future => panic!("must cancel in actual source reads: {}", result.is_ok()),
            }
        }
        observer.assert_observed();
        drop(release);
        assert!(registered.version().is_err());
        assert_eq!(registered.history(), history);
        assert_eq!(r.owner.registry().records().len(), 2);
    }
}

#[tokio::test]
async fn detached_elapsed_budget_is_not_reset_by_worker_or_completion_time() {
    for hold_result in [false, true] {
        let r = Ready::new(/*parent_expires_at*/ 500).await;
        let files = Files::new();
        let (parent, descendant, prepared, _) = authorized(&r).await;
        let raw = slot(&r, &files, parent).await;
        let mut registered = r
            .host
            .register_ridge_readout_owner_v1(
                raw,
                &r.experiment.owner,
                native::selector(&r.publication.config.trust, native::selector_key()),
                &r.owner,
                /*now*/ 50,
            )
            .await
            .unwrap();
        let version = registered.version().unwrap();
        let mut limit = budget();
        limit.maximum_elapsed_micros = 1_000_000;
        let work = registered
            .prepare_detached_descendant_readout_fit_v1(
                &version,
                id("elapsed-detached"),
                &descendant,
                prepared,
                &r.owner,
                limit,
                /*now*/ 50,
            )
            .await
            .unwrap();
        if hold_result {
            let computed = work.compute().await.unwrap();
            tokio::time::sleep(Duration::from_millis(/*millis*/ 1_100)).await;
            assert!(matches!(
                registered
                    .complete_detached_descendant_readout_fit_v1(
                        &version,
                        computed,
                        &descendant,
                        &r.owner,
                        /*now*/ 51,
                    )
                    .await,
                Err(RegisteredRidgeReadoutErrorV1::Fit(
                    RidgeReadoutFitErrorV1::Deadline
                ))
            ));
        } else {
            let (future, release, observer) = running(work).await;
            tokio::time::sleep(Duration::from_millis(/*millis*/ 1_100)).await;
            drop(release);
            assert!(matches!(
                future.await,
                Err(RidgeReadoutFitErrorV1::Deadline)
            ));
            observer.phase.assert_observed();
        }
        assert_eq!(registered.version().unwrap(), version);
        assert_eq!(r.owner.registry().records().len(), 2);
    }
}
