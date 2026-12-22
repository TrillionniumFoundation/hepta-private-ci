//! Real detached g4 computation and the shared C6/C7.3 namespace quota.
use super::*;
use codex_hepta_agentd::DetachedRidgeReadoutG4FitV1;
use codex_hepta_agentd::RidgeReadoutFitErrorV1;
use std::assert_eq;
use std::future::Future;
use std::pin::Pin;
use std::time::Duration;
use tracing::instrument::WithSubscriber;
use tracing_subscriber::prelude::*;

const G2_PHASE: &str = "hepta.ridge.detached.compute";
const G4_PHASE: &str = "hepta.ridge.g4.detached.compute";
type Computing<T> = Pin<Box<dyn Future<Output = Result<T, RidgeReadoutFitErrorV1>>>>;
#[derive(Clone)]
struct ComputeObserver {
    phase: WorkerPhaseObserver,
    name: &'static str,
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
        if context.metadata(id).is_some_and(|m| m.name() == self.name) {
            self.exited.notify_one();
        }
    }
}
async fn running<T: 'static>(
    compute: impl Future<Output = Result<T, RidgeReadoutFitErrorV1>> + 'static,
    name: &'static str,
) -> (Computing<T>, WorkerPhaseRelease, ComputeObserver) {
    let observer = ComputeObserver {
        phase: WorkerPhaseObserver::new(name),
        name,
        exited: Arc::new(tokio::sync::Notify::new()),
    };
    let release = observer.phase.release_guard();
    let mut future: Computing<T> =
        Box::pin(compute.with_subscriber(tracing_subscriber::registry().with(observer.clone())));
    tokio::select! {
        biased;
        _ = observer.phase.notify.notified() => {},
        result = &mut future => panic!("actual worker must enter before release: {}", result.is_ok()),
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
async fn work(
    s: &Setup,
    owner: &mut RegisteredRidgeReadoutOwnerV1<'_>,
    tag: &str,
) -> DetachedRidgeReadoutG4FitV1 {
    let (input, _, _) = prepared(s, owner).await;
    owner
        .prepare_detached_readout_g4_fit_v1(
            &owner.version().unwrap(),
            id(tag),
            input,
            &s.r.owner,
            budget(),
            50,
        )
        .await
        .unwrap()
}
async fn reopen<'a>(
    s: &'a Setup,
    identity: &RidgeReadoutRegistrationIdentityV1,
) -> RegisteredRidgeReadoutOwnerV1<'a> {
    s.r.host
        .reopen_registered_ridge_readout_g3_v1(
            identity,
            cold(&s.r, &s.files, &s.identity, &s.publish).await,
            s.files.handles(),
            &s.r.experiment.owner,
            native::selector(&s.r.publication.config.trust, native::selector_key()),
            &s.r.owner,
            50,
        )
        .await
        .unwrap()
}

#[tokio::test]
async fn g4_entered_worker_allows_real_inference_then_exact_completion_without_install() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = s.registered(slot).await;
    let version = owner.version().unwrap();
    let registry = s.r.owner.registry().snapshot();
    let (input, _, _) = prepared(&s, &mut owner).await;
    let snapshot = input.snapshot().unwrap().clone();
    let summary = input.summary().clone();
    let history = owner.history();
    let task = owner
        .prepare_detached_readout_g4_fit_v1(
            &version,
            id("g4-overlap"),
            input,
            &s.r.owner,
            budget(),
            50,
        )
        .await
        .unwrap();
    let (future, release, observer) = running(task.compute(), G4_PHASE).await;
    let output = owner
        .execute_v1(
            &version,
            id("g4-overlap-call"),
            id("g4-overlap-query"),
            &[-fixture::Q, 0, 0],
            &s.r.owner,
            50,
        )
        .await
        .unwrap();
    assert_eq!(output.output.head_digest, version.head_digest());
    assert_eq!(owner.version().unwrap(), version);
    assert_ne!(owner.history(), history);
    let after_inference = owner.history();
    drop(release);
    let computed = future.await.unwrap();
    observer.phase.assert_observed();
    let candidate = owner
        .complete_detached_readout_g4_fit_v1(&version, computed, &s.r.owner, 50)
        .await
        .unwrap();
    let fit = candidate.numerical();
    assert!(candidate.has_action_change());
    assert_eq!(candidate.proposal_id(), &id("g4-overlap"));
    assert_eq!(candidate.source_summary(), &summary);
    assert_eq!(summary.member_count, 4);
    assert_eq!(summary.additional_members_vs_g3, 1);
    assert_eq!(
        (
            fit.anchor_head_digest(),
            fit.deployed_head_digest(),
            fit.numeric_snapshot_digest(),
            fit.numeric_snapshot_bytes(),
            fit.regularization_q24()
        ),
        (
            snapshot.anchor.head_digest(),
            version.head_digest(),
            snapshot.statistics.snapshot_binding().unwrap().0,
            snapshot.statistics.snapshot_binding().unwrap().1,
            fixture::Q as u64
        ),
    );
    assert_eq!(
        (
            fit.training_fit().head.generation().get(),
            fit.head().generation().get()
        ),
        (1, 4)
    );
    assert!(
        candidate.cost().numeric_elapsed_micros
            <= candidate.cost().validated_operation_elapsed_micros
    );
    assert_eq!(owner.version().unwrap(), version, "a fit does not adopt g4");
    assert_eq!(owner.history(), after_inference);
    assert_eq!(s.r.owner.registry().snapshot(), registry);
    assert_eq!(
        candidate
            .into_fixed_anchor_state()
            .unwrap()
            .snapshot()
            .unwrap(),
        &snapshot
    );
}

#[tokio::test]
async fn entered_g2_worker_across_actual_g3_adoption_blocks_g4_on_the_same_quota() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = register(&s.r, slot).await;
    let g2 = owner.version().unwrap();
    let (_, descendant, input, _) = authorized(&s.r).await;
    let old = owner
        .prepare_detached_descendant_readout_fit_v1(
            &g2,
            id("g2-across-g3-adoption"),
            &descendant,
            input,
            &s.r.owner,
            budget(),
            50,
        )
        .await
        .unwrap();
    let (future, release, observer) = running(old.compute(), G2_PHASE).await;
    let namespace = owner.registration_identity().namespace_digest;
    adopt(&s.r, &s.files, &s.identity, &s.publish, &mut owner).await;
    let g3 = owner.version().unwrap();
    assert_eq!(owner.registration_identity().namespace_digest, namespace);
    assert!(g3.epoch() > g2.epoch());
    let (input, _, _) = prepared(&s, &mut owner).await;
    assert!(matches!(
        owner
            .prepare_detached_readout_g4_fit_v1(
                &g3,
                id("g4-blocked-by-entered-g2"),
                input,
                &s.r.owner,
                budget(),
                50,
            )
            .await,
        Err(RegisteredRidgeReadoutErrorV1::Fit(
            RidgeReadoutFitErrorV1::Busy
        ))
    ));
    assert_eq!(owner.version().unwrap(), g3);
    drop(release);
    let old_result = future.await.unwrap();
    observer.phase.assert_observed();
    assert!(matches!(
        owner
            .complete_detached_descendant_readout_fit_v1(
                &g3,
                old_result,
                &descendant,
                &s.r.owner,
                50,
            )
            .await,
        Err(RegisteredRidgeReadoutErrorV1::RetiredG2)
    ));
    let next = work(&s, &mut owner, "g4-after-g2-worker-exit")
        .await
        .compute()
        .await
        .unwrap();
    let candidate = owner
        .complete_detached_readout_g4_fit_v1(&g3, next, &s.r.owner, 50)
        .await
        .unwrap();
    assert_eq!(candidate.numerical().head().generation().get(), 4);
    assert_eq!(owner.version().unwrap(), g3);
    assert_eq!(s.r.owner.registry().records().len(), 3);
}

#[tokio::test]
async fn cancelled_entered_g4_worker_keeps_quota_across_real_owner_reopen() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = s.registered(slot).await;
    let version = owner.version().unwrap();
    let identity = owner.registration_identity().clone();
    let task = work(&s, &mut owner, "g4-cancel-entered").await;
    let (future, release, observer) = running(task.compute(), G4_PHASE).await;
    drop(future);
    let history = owner.history();
    assert_eq!(owner.version().unwrap(), version);
    drop(owner);
    let mut owner = reopen(&s, &identity).await;
    let current = owner.version().unwrap();
    assert!(current.epoch() > version.epoch());
    assert!(owner.history().records.len() > history.records.len());
    let (input, _, _) = prepared(&s, &mut owner).await;
    assert!(matches!(
        owner
            .prepare_detached_readout_g4_fit_v1(
                &current,
                id("g4-busy-after-reopen"),
                input,
                &s.r.owner,
                budget(),
                50,
            )
            .await,
        Err(RegisteredRidgeReadoutErrorV1::Fit(
            RidgeReadoutFitErrorV1::Busy
        ))
    ));
    assert_eq!(owner.version().unwrap(), current);
    drop(release);
    tokio::time::timeout(Duration::from_secs(5), observer.exited.notified())
        .await
        .unwrap();
    observer.phase.assert_observed();
    let computed = work(&s, &mut owner, "g4-after-cancelled-worker-exit")
        .await
        .compute()
        .await
        .unwrap();
    let candidate = owner
        .complete_detached_readout_g4_fit_v1(&current, computed, &s.r.owner, 50)
        .await
        .unwrap();
    assert_eq!(
        candidate.proposal_id(),
        &id("g4-after-cancelled-worker-exit")
    );
    assert_eq!(owner.version().unwrap(), current);
    assert_eq!(
        s.r.owner.registry().records().len(),
        3,
        "cancellation emitted no artifact"
    );
}

#[path = "shared_ridge_g4_detached_failures.rs"]
mod failures;
#[path = "shared_ridge_g4_detached_retention.rs"]
mod retention;

#[path = "shared_ridge_g4_trial_binding.rs"]
mod trial_binding;
