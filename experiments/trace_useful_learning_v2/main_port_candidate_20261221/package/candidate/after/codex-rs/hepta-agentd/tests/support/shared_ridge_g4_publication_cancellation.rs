//! Cancellation at observed real SQLx workers, without production pause hooks.
use super::*;
use tracing_subscriber::prelude::*;

#[derive(Clone)]
struct AfterPayload {
    inner: WorkerPhaseObserver,
    payload: PathBuf,
}
impl<S> tracing_subscriber::Layer<S> for AfterPayload
where S: tracing::Subscriber + for<'a> tracing_subscriber::registry::LookupSpan<'a> {
    fn on_enter(&self, id: &tracing::span::Id, context: tracing_subscriber::layer::Context<'_, S>) {
        if self.payload.is_file() { self.inner.on_enter(id, context); }
    }
}

#[tokio::test]
async fn g4_publication_actual_post_ack_future_cancel_keeps_history_and_closes_consumer() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = registered(&s, &s.r.experiment.owner, slot).await;
    let version = owner.version().unwrap();
    let (mut candidate, _) = publication_failures::built(&s, &mut owner, "g4-post-ack-cancel").await;
    let request = request4(&s.r, &candidate);
    let identity = save4(&s, &candidate, &request);
    let payload = s.r.publication.config.root.join("payloads")
        .join(format!("{}-{}.bin", request.operation_id, candidate.pin().head_digest));
    assert!(!payload.exists());
    let history = owner.history();
    drop(owner.publish_descendant_readout_artifact_v4(&version, &mut candidate, &mut s.r.owner, request.clone()));
    assert_eq!(owner.version().unwrap(), version);
    assert!(!payload.exists());
    let observer = WorkerPhaseObserver::new("hepta.ridge.g4.authorized_sources");
    let release = observer.release_guard();
    let subscriber = tracing_subscriber::registry().with(AfterPayload { inner: observer.clone(), payload });
    {
        // No other publisher exists in this fixture. The precheck has no g4
        // payload; the later source phase is reached only after publish returns.
        let future = owner.publish_descendant_readout_artifact_v4(&version, &mut candidate, &mut s.r.owner, request.clone())
            .with_subscriber(subscriber);
        tokio::pin!(future);
        tokio::select! {
            biased;
            _ = observer.notify.notified() => {},
            result = &mut future => panic!("real post-publication source phase required: {}", result.is_ok()),
        }
    }
    observer.assert_observed();
    // Establish actual committed authority, not merely file creation.
    let ack = candidate.publication_history(&s.r.owner, &request).unwrap().expect("actual ACK before cancellation");
    assert!(owner.version().is_err());
    assert_eq!(owner.history(), history);
    drop(release);
    let error = owner.publish_descendant_readout_artifact_v4(&version, &mut candidate, &mut s.r.owner, request.clone())
        .await.err().unwrap();
    let RidgeReadoutPublicationErrorV4::PublishedUnavailable { receipt, .. } = error else { panic!("closed consumer retains ACK"); };
    assert_eq!(*receipt, ack);
    assert!(load4(&s, &request, &identity).await.is_ok(), "current sources may cold-load published bytes without reviving the runtime");
    assert_eq!(s.r.owner.registry().records().len(), 4);
}

#[tokio::test]
async fn g4_cold_actual_source_cancel_closes_candidate_without_mutating_any_journal() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = registered(&s, &s.r.experiment.owner, slot).await;
    let version = owner.version().unwrap();
    let (mut candidate, _) = publication_failures::built(&s, &mut owner, "g4-cold-cancel").await;
    let request = request4(&s.r, &candidate);
    let identity = save4(&s, &candidate, &request);
    let ack = owner.publish_descendant_readout_artifact_v4(&version, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
    let history = owner.history();
    let mut restored = load4(&s, &request, &identity).await.unwrap();
    drop(restored.host.revalidate_loaded_readout_candidate_v4(&mut restored.candidate, &s.r.experiment.owner, &s.r.owner, 50));
    assert!(restored.candidate.manifest().is_ok());
    let observer = WorkerPhaseObserver::new("hepta.ridge.g4.authorized_sources");
    let release = observer.release_guard();
    {
        let future = restored.host.revalidate_loaded_readout_candidate_v4(&mut restored.candidate,
            &s.r.experiment.owner, &s.r.owner, 50).with_subscriber(observer.subscriber());
        tokio::pin!(future);
        tokio::select! {
            biased;
            _ = observer.notify.notified() => {},
            result = &mut future => panic!("actual cold g4 source worker required: {}", result.is_ok()),
        }
    }
    observer.assert_observed(); drop(release);
    assert!(restored.candidate.manifest().is_err());
    assert!(matches!(restored.host.revalidate_loaded_readout_candidate_v4(&mut restored.candidate,
        &s.r.experiment.owner, &s.r.owner, 50).await,
        Err(RidgeReadoutPublicationErrorV4::Readout(codex_hepta_agentd::RidgeReadoutErrorV1::Closed))));
    assert_eq!(owner.version().unwrap(), version);
    assert_eq!(owner.history(), history);
    assert_eq!(candidate.publication_history(&s.r.owner, &request).unwrap(), Some(ack));
}
