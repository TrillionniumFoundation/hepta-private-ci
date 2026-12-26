//! Actual g2-slot fitting, retained input continuation and owner failure paths.
use super::super::readout::Files;
use super::super::readout::open;
use super::*;
use codex_hepta_agentd::RidgeReadoutErrorV1;
use codex_hepta_agentd::RidgeReadoutFitBudgetV1;
use codex_hepta_agentd::RidgeReadoutFitErrorV1;
use codex_hepta_agentd::SharedRidgeReadoutBuildOutcomeV3;
use codex_hepta_neuron::decode_cell_head_payload_v1;
use tracing::instrument::WithSubscriber;

fn budget() -> RidgeReadoutFitBudgetV1 {
    RidgeReadoutFitBudgetV1 {
        maximum_elapsed_micros: 60_000_000,
        maximum_numeric_working_bytes: 2 << 20,
    }
}

async fn authorized_rows(
    r: &Ready,
    source: &SharedExperienceUseV1,
    dataset: DatasetSnapshotReceiptV3,
) -> (
    CurrentPublishedRidgeParent,
    DescendantRidgeReplayHostV2,
    PreparedDescendantRidgeInputV2,
) {
    let mut parent = r.parent().await;
    let state = r
        .host
        .prepare_fixed_anchor_ridge_state_v1(
            &mut parent,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(source, dataset.clone())],
            /*now*/ 50,
        )
        .await
        .unwrap();
    let descendant = r
        .host
        .ridge_descendant_target_v2(&mut parent, &r.experiment.owner, &r.owner, /*now*/ 50)
        .await
        .unwrap();
    let current = grant(r, source, &descendant).await;
    let prepared = descendant
        .prepare_descendant_ridge_sources_v2(
            state,
            &mut parent,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&current, dataset)],
            /*now*/ 50,
        )
        .await
        .unwrap();
    (parent, descendant, prepared)
}

#[tokio::test]
async fn fit_real_slot_uses_original_anchor_and_does_not_adopt_the_candidate() {
    let mut r = Ready::new(/*parent_expires_at*/ 500).await;
    let mut body = fixture::content();
    r.append_equal_decision("fit-third", &mut body);
    let (source, _) = r.wrapper("fit-three-rows", &body).await;
    let dataset = freeze(&r.experiment.owner, "fit-three-dataset");
    let (_parent, descendant, prepared) = authorized_rows(&r, &source, dataset).await;
    let snapshot = prepared.snapshot().unwrap().clone();
    let files = Files::new(/*capacity*/ 32);
    let mut slot = open(&r, &files).await;
    let version = slot.version().unwrap();
    let history = slot.history();
    let registry = r.owner.registry().snapshot();
    let records = r.experiment.owner.records().unwrap();
    let deployed =
        decode_cell_head_payload_v1(&r.request.payload, r.pin.artifact.numerical.head_digest)
            .unwrap();
    let candidate = slot
        .fit_descendant_readout_v1(
            &version,
            id("fit-third-candidate"),
            &descendant,
            prepared,
            &r.experiment.owner,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    let fit = candidate.numerical();
    assert!(candidate.has_action_change());
    assert_eq!(
        (
            fit.anchor_head_digest(),
            fit.deployed_head_digest(),
            fit.numeric_snapshot_digest(),
            fit.numeric_snapshot_bytes(),
            fit.regularization_q24(),
            fit.training_fit().sample_count
        ),
        (
            snapshot.anchor.head_digest(),
            deployed.head_digest(),
            snapshot.statistics.snapshot_binding().unwrap().0,
            snapshot.statistics.snapshot_binding().unwrap().1,
            fixture::Q as u64,
            3
        ),
    );
    assert_eq!(
        (
            fit.training_fit().head.generation().get(),
            fit.head().generation().get()
        ),
        (1, 3),
    );
    let n = deployed.input_width() * deployed.action_width();
    assert_eq!(
        (
            &fit.head().weights_q24()[n..],
            &fit.head().bias_q24()[deployed.action_width()..],
            fit.head().abstain_threshold_q24()
        ),
        (
            &deployed.weights_q24()[n..],
            &deployed.bias_q24()[deployed.action_width()..],
            deployed.abstain_threshold_q24()
        ),
    );
    assert_eq!(candidate.binding().expected_version, version);
    assert_eq!(candidate.binding().input.member_count, 3);
    assert!(
        candidate.cost().numeric_elapsed_micros
            <= candidate.cost().validated_operation_elapsed_micros
    );
    assert_eq!(slot.version().unwrap(), version);
    assert_eq!(slot.history(), history);
    assert_eq!(r.owner.registry().snapshot(), registry);
    assert_eq!(r.experiment.owner.records().unwrap(), records);
    let retained = candidate.into_fixed_anchor_state().unwrap();
    assert_eq!(retained.snapshot().unwrap(), &snapshot);
}

#[tokio::test]
async fn no_parameter_change_returns_new_unique_rows_for_real_extension_and_retry() {
    let mut body = fixture::content();
    for row in body["observations"].as_array_mut().unwrap() {
        row["features_q24"][1] = serde_json::json!(fixture::Q);
    }
    let mut r = Ready::new_with_content(/*parent_expires_at*/ 500, &body).await;
    r.append_equal_decision("fit-zero-residual-third", &mut body);
    body["observations"][2]["features_q24"] =
        serde_json::json!([-3 * fixture::Q / 2, 3 * fixture::Q / 2, 0]);
    // With the original zero prior and lambda=1, the first two rows give
    // x coefficients +/-1/3, and y/bias 1/5. This new read row has zero
    // unquantized residual. Its intercept contribution is still retained.
    let (source, _) = r.wrapper("fit-zero-residual-wrapper", &body).await;
    let dataset = freeze(&r.experiment.owner, "fit-zero-residual-dataset");
    let (mut parent, descendant, prepared) = authorized_rows(&r, &source, dataset).await;
    let before = prepared.snapshot().unwrap().clone();
    assert_eq!(before.statistics.sample_count(), 3);
    let files = Files::new(/*capacity*/ 32);
    let mut slot = open(&r, &files).await;
    let history = slot.history();
    let registry = r.owner.registry().snapshot();
    let fitted = slot
        .fit_descendant_readout_v1(
            &slot.version().unwrap(),
            id("fit-no-change-third"),
            &descendant,
            prepared,
            &r.experiment.owner,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert!(!fitted.has_action_change());
    assert_eq!(fitted.binding().input.member_count, 3);
    let SharedRidgeReadoutBuildOutcomeV3::NoParameterChange(fitted) = slot
        .build_descendant_readout_artifact_v3(
            &slot.version().unwrap(),
            fitted,
            &descendant,
            &r.experiment.owner,
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap()
    else {
        panic!("unchanged action parameters must return their retained input");
    };
    let mut state = fitted.into_fixed_anchor_state().unwrap();
    assert_eq!(state.snapshot().unwrap(), &before);
    assert_eq!(slot.history(), history);
    assert_eq!(r.owner.registry().snapshot(), registry);

    r.append_equal_decision("fit-fourth-after-no-change", &mut body);
    let (fourth, _) = r.wrapper("fit-four-rows-wrapper", &body).await;
    let dataset = freeze(&r.experiment.owner, "fit-four-dataset");
    r.host
        .extend_fixed_anchor_ridge_state_v1(
            &mut state,
            &mut parent,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&fourth, dataset.clone())],
            /*now*/ 50,
        )
        .await
        .unwrap();
    let after = state.snapshot().unwrap().clone();
    assert_eq!(after.statistics.sample_count(), 4);
    assert!(
        before
            .members
            .iter()
            .all(|member| after.members.contains(member))
    );
    assert_ne!(
        before.statistics.snapshot_binding().unwrap(),
        after.statistics.snapshot_binding().unwrap(),
    );
    let fourth = grant(&r, &fourth, &descendant).await;
    let prepared = descendant
        .prepare_descendant_ridge_sources_v2(
            state,
            &mut parent,
            &r.experiment.owner,
            &r.owner,
            &[r.batch(&fourth, dataset)],
            /*now*/ 50,
        )
        .await
        .unwrap();
    let retried = slot
        .fit_descendant_readout_v1(
            &slot.version().unwrap(),
            id("fit-after-retained-third"),
            &descendant,
            prepared,
            &r.experiment.owner,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert!(retried.has_action_change());
    assert_eq!(retried.binding().input.member_count, 4);
    assert_eq!(
        retried.numerical().numeric_snapshot_digest(),
        after.statistics.snapshot_binding().unwrap().0,
    );
    assert_eq!(
        retried
            .into_fixed_anchor_state()
            .unwrap()
            .snapshot()
            .unwrap(),
        &after
    );
    assert_eq!(slot.history(), history);
    assert_eq!(r.owner.registry().snapshot(), registry);
}

#[tokio::test]
async fn fit_other_slot_stale_epoch_and_pending_do_not_mutate_the_current_slot() {
    let r = Ready::new(/*parent_expires_at*/ 500).await;
    let first_files = Files::new(/*capacity*/ 32);
    let first = open(&r, &first_files).await;
    let files = Files::new(/*capacity*/ 32);
    let mut slot = open(&r, &files).await;
    let before = slot.history();
    let (_p, descendant, prepared, _) = authorized(&r).await;
    assert!(matches!(
        slot.fit_descendant_readout_v1(
            &first.version().unwrap(),
            id("fit-wrong-slot"),
            &descendant,
            prepared,
            &r.experiment.owner,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await,
        Err(RidgeReadoutFitErrorV1::Readout(
            RidgeReadoutErrorV1::Conflict
        ))
    ));
    assert_eq!(slot.history(), before);
    let stale = slot.version().unwrap();
    slot.advance_epoch(&stale, &r.experiment.owner, &r.owner, /*now*/ 50)
        .await
        .unwrap();
    let version = slot.version().unwrap();
    let before = slot.history();
    let (_p, descendant, prepared, _) = authorized(&r).await;
    assert!(matches!(
        slot.fit_descendant_readout_v1(
            &stale,
            id("fit-stale-epoch"),
            &descendant,
            prepared,
            &r.experiment.owner,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await,
        Err(RidgeReadoutFitErrorV1::Readout(
            RidgeReadoutErrorV1::Conflict
        ))
    ));
    assert_eq!(slot.version().unwrap(), version);
    assert_eq!(slot.history(), before);
    let ticket = slot
        .begin(
            &version,
            id("fit-pending"),
            id("fit-pending-query"),
            &[0, 0, 0],
            &r.experiment.owner,
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    let before = slot.history();
    let (_p, descendant, prepared, _) = authorized(&r).await;
    assert!(matches!(
        slot.fit_descendant_readout_v1(
            &slot.version().unwrap(),
            id("fit-while-pending"),
            &descendant,
            prepared,
            &r.experiment.owner,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await,
        Err(RidgeReadoutFitErrorV1::Readout(
            RidgeReadoutErrorV1::Pending
        ))
    ));
    assert_eq!(slot.history(), before);
    slot.complete(&ticket, &r.experiment.owner, &r.owner, /*now*/ 50)
        .await
        .unwrap();
}

#[tokio::test]
async fn fit_rechecks_both_old_and_explicit_descendant_grants() {
    for revoke_old in [false, true] {
        let r = Ready::new(/*parent_expires_at*/ 500).await;
        let (_p, descendant, prepared, new_source) = authorized(&r).await;
        let files = Files::new(/*capacity*/ 32);
        let mut slot = open(&r, &files).await;
        let history = slot.history();
        let registry = r.owner.registry().snapshot();
        r.store
            .revoke_shared_experience(
                &r.memory_owner,
                if revoke_old { &r.current } else { &new_source },
            )
            .await
            .unwrap();
        assert!(
            slot.fit_descendant_readout_v1(
                &slot.version().unwrap(),
                id("fit-revoked"),
                &descendant,
                prepared,
                &r.experiment.owner,
                &r.owner,
                budget(),
                /*now*/ 50,
            )
            .await
            .is_err()
        );
        assert!(slot.version().is_err());
        assert_eq!(slot.history(), history);
        assert_eq!(r.owner.registry().snapshot(), registry);
    }
}

#[tokio::test]
async fn fit_cancellation_in_real_descendant_read_closes_the_slot() {
    let r = Ready::new(/*parent_expires_at*/ 500).await;
    let (_p, descendant, prepared, _) = authorized(&r).await;
    let files = Files::new(/*capacity*/ 32);
    let mut slot = open(&r, &files).await;
    let version = slot.version().unwrap();
    let history = slot.history();
    let observer = WorkerPhaseObserver::new("hepta.ridge.descendant.authorized_source");
    let release = observer.release_guard();
    {
        let future = slot
            .fit_descendant_readout_v1(
                &version,
                id("fit-cancelled"),
                &descendant,
                prepared,
                &r.experiment.owner,
                &r.owner,
                budget(),
                /*now*/ 50,
            )
            .with_subscriber(observer.subscriber());
        tokio::pin!(future);
        tokio::select! {
            biased;
            _ = observer.notify.notified() => {},
            result = &mut future => panic!("must cancel inside the actual source read, success={}", result.is_ok()),
        }
    }
    observer.assert_observed();
    drop(release);
    assert!(slot.version().is_err());
    assert_eq!(slot.history(), history);
}

#[tokio::test]
async fn fit_budget_and_elapsed_owner_checks_fail_without_a_candidate() {
    let r = Ready::new(/*parent_expires_at*/ 500).await;
    let files = Files::new(/*capacity*/ 32);
    let mut slot = open(&r, &files).await;
    let version = slot.version().unwrap();
    let history = slot.history();
    for invalid in [
        RidgeReadoutFitBudgetV1 {
            maximum_elapsed_micros: 0,
            maximum_numeric_working_bytes: 2 << 20,
        },
        RidgeReadoutFitBudgetV1 {
            maximum_elapsed_micros: 60_000_000,
            maximum_numeric_working_bytes: (2 << 20) - 1,
        },
    ] {
        let (_p, descendant, prepared, _) = authorized(&r).await;
        assert!(matches!(
            slot.fit_descendant_readout_v1(
                &version,
                id("fit-invalid-budget"),
                &descendant,
                prepared,
                &r.experiment.owner,
                &r.owner,
                invalid,
                /*now*/ 50,
            )
            .await,
            Err(RidgeReadoutFitErrorV1::Budget)
        ));
        assert_eq!(slot.version().unwrap(), version);
    }
    let (_p, descendant, prepared, _) = authorized(&r).await;
    let observer = WorkerPhaseObserver::new("hepta.ridge.descendant.authorized_source");
    let release = observer.release_guard();
    let mut short = budget();
    short.maximum_elapsed_micros = 1;
    let result = {
        let future = slot
            .fit_descendant_readout_v1(
                &version,
                id("fit-deadline"),
                &descendant,
                prepared,
                &r.experiment.owner,
                &r.owner,
                short,
                /*now*/ 50,
            )
            .with_subscriber(observer.subscriber());
        tokio::pin!(future);
        tokio::select! {
            biased;
            _ = observer.notify.notified() => {},
            result = &mut future => panic!("must observe the real pre-fit owner read, success={}", result.is_ok()),
        }
        tokio::time::sleep(std::time::Duration::from_millis(2)).await;
        observer.assert_observed();
        drop(release);
        future.await
    };
    assert!(matches!(result, Err(RidgeReadoutFitErrorV1::Deadline)));
    assert!(slot.version().is_err());
    assert_eq!(slot.history(), history);
}

#[tokio::test]
async fn fit_same_receipts_in_a_different_real_memory_owner_are_not_a_capability() {
    let r = Ready::new(/*parent_expires_at*/ 500).await;
    let (_p, descendant, prepared, _) = authorized(&r).await;
    let (_other_root, store) = cloned_store(&r).await;
    let other = super::super::host(store, &r.current);
    let (snapshot, payload) = r.publication.parameter_files(&r.owner, &r.request);
    let parent = other
        .read_current_published_ridge_parent(
            &r.pin,
            &r.experiment.owner,
            &r.owner,
            &r.request,
            snapshot,
            payload,
            /*now*/ 50,
        )
        .await
        .unwrap();
    let files = Files::new(/*capacity*/ 32);
    let mut slot = other
        .open_ridge_readout_slot_v1(
            id("fit-other-memory"),
            parent,
            files.handles(),
            &r.experiment.owner,
            &r.owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    let history = slot.history();
    assert!(matches!(
        slot.fit_descendant_readout_v1(
            &slot.version().unwrap(),
            id("fit-other-memory-candidate"),
            &descendant,
            prepared,
            &r.experiment.owner,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await,
        Err(RidgeReadoutFitErrorV1::Readout(
            RidgeReadoutErrorV1::Binding("live readout fit parent/composition")
        ))
    ));
    assert!(slot.version().is_err());
    assert_eq!(slot.history(), history);
}

#[tokio::test]
async fn recovered_input_after_unchanged_fit_cannot_outlive_original_source_grant() {
    let r = Ready::new(/*parent_expires_at*/ 500).await;
    let (mut parent, descendant, prepared, _) = authorized(&r).await;
    let before = prepared.snapshot().unwrap().clone();
    let files = Files::new(/*capacity*/ 32);
    let mut slot = open(&r, &files).await;
    let fitted = slot
        .fit_descendant_readout_v1(
            &slot.version().unwrap(),
            id("fit-recover-withdrawn"),
            &descendant,
            prepared,
            &r.experiment.owner,
            &r.owner,
            budget(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert!(!fitted.has_action_change());
    let mut state = fitted.into_fixed_anchor_state().unwrap();
    assert_eq!(state.snapshot().unwrap(), &before);
    r.store
        .revoke_shared_experience(&r.memory_owner, &r.current)
        .await
        .unwrap();
    assert!(
        r.host
            .extend_fixed_anchor_ridge_state_v1(
                &mut state,
                &mut parent,
                &r.experiment.owner,
                &r.owner,
                &[],
                /*now*/ 50,
            )
            .await
            .is_err()
    );
    assert!(state.snapshot().is_err());
    assert!(
        r.host
            .ridge_descendant_target_v2(&mut parent, &r.experiment.owner, &r.owner, /*now*/ 50,)
            .await
            .is_err()
    );
}
