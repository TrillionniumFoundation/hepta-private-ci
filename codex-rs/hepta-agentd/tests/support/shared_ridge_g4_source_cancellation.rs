//! Actual SQLx worker cancellation: future drop is not a simulated owner flag.
use super::super::super::cancellation::AfterAppend;
use super::*;
use tracing_subscriber::prelude::*;

#[tokio::test]
async fn g4_actual_new_scope_future_cancel_closes_input_and_runtime() {
    for revalidate in [false, true] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut owner = s.registered(slot).await;
        let version = owner.version().unwrap();
        let target = owner
            .ridge_g4_target_v1(&version, &s.r.owner, 50)
            .await
            .unwrap();
        let source = grant_g4(&s.r, &s.original4, &target).await;
        let old = [s.original_batch()];
        let new = [s.r.batch(&source, s.dataset4.clone())];
        let mut input = if revalidate {
            Some(
                owner
                    .prepare_ridge_g4_sources_v1(
                        &version,
                        &target,
                        RidgeG4InputOriginV1::CurrentG3Members,
                        &old,
                        &new,
                        &s.r.owner,
                        50,
                    )
                    .await
                    .unwrap(),
            )
        } else {
            None
        };
        let history = owner.history();
        if let Some(input) = input.as_mut() {
            drop(owner.revalidate_ridge_g4_sources_v1(&version, input, &s.r.owner, 50));
            assert!(
                input.snapshot().is_ok(),
                "unpolled async method has not taken input"
            );
        } else {
            drop(owner.prepare_ridge_g4_sources_v1(
                &version,
                &target,
                RidgeG4InputOriginV1::CurrentG3Members,
                &old,
                &new,
                &s.r.owner,
                50,
            ));
        }
        assert_eq!(owner.version().unwrap(), version);
        let observer = WorkerPhaseObserver::new("hepta.ridge.g4.authorized_sources");
        let release = observer.release_guard();
        {
            let future = async {
                if let Some(input) = input.as_mut() {
                    owner
                        .revalidate_ridge_g4_sources_v1(&version, input, &s.r.owner, 50)
                        .await
                } else {
                    owner
                        .prepare_ridge_g4_sources_v1(
                            &version,
                            &target,
                            RidgeG4InputOriginV1::CurrentG3Members,
                            &old,
                            &new,
                            &s.r.owner,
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
                result = &mut future => panic!("must reach actual new g4 worker: {}", result.is_ok()),
            }
        }
        observer.assert_observed();
        drop(release);
        assert!(owner.version().is_err());
        if let Some(input) = input {
            assert!(input.snapshot().is_err());
        }
        assert_eq!(owner.history(), history);
        assert!(
            owner
                .adoption_receipt(&id("g4-target-parent-adoption"))
                .is_some()
        );
    }
}

#[tokio::test]
async fn g4_pending_forward_does_not_authorize_training_and_cold_recovery_fences_input() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = s.registered(slot).await;
    let version = owner.version().unwrap();
    let registration = owner.registration_identity().clone();
    let (mut input, source, target) = prepared(&s, &mut owner).await;
    let journal = s.files.root.path().join("journal");
    let previous_bytes = fs::metadata(&journal).unwrap().len();
    let observer = WorkerPhaseObserver::new("hepta.ridge.descendant.authorized_source");
    let release = observer.release_guard();
    let subscriber = tracing_subscriber::registry().with(AfterAppend {
        inner: observer.clone(),
        journal,
        previous_bytes,
    });
    {
        let future = owner
            .execute_v1(
                &version,
                id("g4-pending-forward"),
                id("g4-pending-query"),
                &[0, 0, 0],
                &s.r.owner,
                50,
            )
            .with_subscriber(subscriber);
        tokio::pin!(future);
        tokio::select! {
            biased;
            _ = observer.notify.notified() => {},
            result = &mut future => panic!("must stop after actual durable Begin: {}", result.is_ok()),
        }
    }
    observer.assert_observed();
    drop(release);
    let pending_history = owner.history();
    assert_eq!(
        pending_history.records.last().unwrap().kind,
        RidgeReadoutRecordKindV1::Begin
    );
    assert!(matches!(
        owner
            .prepare_ridge_g4_sources_v1(
                &version,
                &target,
                RidgeG4InputOriginV1::CurrentG3Members,
                &[s.original_batch()],
                &[s.r.batch(&source, s.dataset4.clone())],
                &s.r.owner,
                50,
            )
            .await,
        Err(RegisteredRidgeReadoutErrorV1::Readout(
            RidgeReadoutErrorV1::Closed
        ))
    ));
    assert_eq!(owner.history(), pending_history);
    assert!(
        input.snapshot().is_ok(),
        "a separate prepared request has not been consumed"
    );
    drop(owner);
    let mut reopened =
        s.r.host
            .reopen_registered_ridge_readout_g3_v1(
                &registration,
                cold(&s.r, &s.files, &s.identity, &s.publish).await,
                s.files.handles(),
                &s.r.experiment.owner,
                native::selector(&s.r.publication.config.trust, native::selector_key()),
                &s.r.owner,
                50,
            )
            .await
            .unwrap();
    let fresh = reopened.version().unwrap();
    assert!(fresh.epoch() > version.epoch());
    let history = reopened.history();
    assert_eq!(
        history.records[pending_history.records.len()..]
            .iter()
            .map(|record| record.kind.clone())
            .collect::<Vec<_>>(),
        vec![
            RidgeReadoutRecordKindV1::Aborted,
            RidgeReadoutRecordKindV1::EpochAdvance
        ]
    );
    assert!(matches!(
        reopened
            .revalidate_ridge_g4_sources_v1(&fresh, &mut input, &s.r.owner, 50,)
            .await,
        Err(RegisteredRidgeReadoutErrorV1::Source(
            SharedRidgeCellErrorV1::Binding("g4 request epoch/Memory")
        ))
    ));
    assert!(input.snapshot().is_err());
    assert_eq!(reopened.version().unwrap(), fresh);
    let next = reopened
        .prepare_ridge_g4_sources_v1(
            &fresh,
            &target,
            RidgeG4InputOriginV1::CurrentG3Members,
            &[s.original_batch()],
            &[s.r.batch(&source, s.dataset4.clone())],
            &s.r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(next.summary().member_count, 4);
    assert_eq!(reopened.history(), history);
    assert_eq!(s.r.owner.registry().records().len(), 3);
}
