//! Real post-append worker cancellation, with no production pause hook.
use super::*;
use tracing_subscriber::prelude::*;

#[derive(Clone)]
struct AfterAppend {
    inner: WorkerPhaseObserver,
    journal: PathBuf,
    previous_bytes: u64,
}
impl<S> tracing_subscriber::Layer<S> for AfterAppend
where S: tracing::Subscriber + for<'a> tracing_subscriber::registry::LookupSpan<'a> {
    fn on_enter(&self, id: &tracing::span::Id, context: tracing_subscriber::layer::Context<'_, S>) {
        if fs::metadata(&self.journal).is_ok_and(|m| m.len() > self.previous_bytes) {
            self.inner.on_enter(id, context);
        }
    }
}

#[tokio::test]
async fn cancelled_g4_adoption_keeps_tag7_and_cancelled_forward_recovers_only_real_pending() {
    for phase in ["adopt", "forward"] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut runtime = registered(&s, &s.r.experiment.owner, slot).await;
        let registration = runtime.registration_identity().clone();
        let g3 = runtime.version().unwrap();
        let (mut candidate, request, identity, _) = built(&s, &mut runtime, "c75-cancel-fit").await;
        runtime.publish_descendant_readout_artifact_v4(&g3, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
        // Dropping an entirely unpolled public Future performs no transition.
        let history = runtime.history();
        drop(runtime.adopt_g4_v1(&g3, id("c75-unpolled-adopt"), load4(&s, &request, &identity).await.unwrap(),
            native::selection(&s.r, &request), &s.r.owner, 50));
        assert_eq!(runtime.version().unwrap(), g3);
        assert_eq!(runtime.history(), history);
        let mut restored = Some(load4(&s, &request, &identity).await.unwrap());
        if phase == "forward" {
            runtime.adopt_g4_v1(&g3, id("c75-cancel-adopt"), restored.take().unwrap(),
                native::selection(&s.r, &request), &s.r.owner, 50).await.unwrap();
        }
        let version = runtime.version().unwrap();
        let journal = s.files.root.path().join("journal");
        let previous_bytes = fs::metadata(&journal).unwrap().len();
        let observer = WorkerPhaseObserver::new("hepta.ridge.g4.authorized_sources");
        let release = observer.release_guard();
        let subscriber = tracing_subscriber::registry().with(AfterAppend {
            inner: observer.clone(), journal, previous_bytes,
        });
        {
            let future = async {
                if phase == "adopt" {
                    runtime.adopt_g4_v1(&version, id("c75-cancel-adopt"), restored.take().unwrap(),
                        native::selection(&s.r, &request), &s.r.owner, 50).await.map(|_| ())
                } else {
                    runtime.execute_v1(&version, id("c75-cancel-forward"), id("c75-cancel-query"),
                        &[0, 0, 0], &s.r.owner, 50).await.map(|_| ())
                }
            }.with_subscriber(subscriber);
            tokio::pin!(future);
            tokio::select! {
                biased;
                _ = observer.notify.notified() => {},
                result = &mut future => panic!("actual post-append worker required: {}", result.is_ok()),
            }
        }
        observer.assert_observed();
        drop(release);
        assert!(runtime.version().is_err());
        let receipt = runtime.g4_adoption_receipt(&id("c75-cancel-adopt")).unwrap();
        let before = runtime.history();
        assert_eq!(before.records.last().unwrap().kind,
            if phase == "adopt" { RidgeReadoutRecordKindV1::AdoptedG4 } else { RidgeReadoutRecordKindV1::Begin });
        drop(runtime);
        let mut recovered = reopen4(&s, &s.r.experiment.owner, &registration, &request, &identity).await;
        assert_eq!(recovered.g4_adoption_receipt(&id("c75-cancel-adopt")), Some(receipt));
        let history = recovered.history();
        assert_eq!(history.records[..before.records.len()], before.records);
        let tail = history.records[before.records.len()..].iter().map(|r| r.kind.clone()).collect::<Vec<_>>();
        assert_eq!(tail, if phase == "adopt" {
            vec![RidgeReadoutRecordKindV1::EpochAdvance]
        } else {
            vec![RidgeReadoutRecordKindV1::Aborted, RidgeReadoutRecordKindV1::EpochAdvance]
        });
        let current = recovered.version().unwrap();
        let output = recovered.execute_v1(&current, id("c75-after-cancel"), id("c75-after-cancel-query"),
            &[0, 0, 0], &s.r.owner, 50).await.unwrap();
        assert_eq!(output.output.head_digest, current.head_digest());
        if phase == "forward" {
            assert!(matches!(recovered.readback_v1(&id("c75-cancel-forward"), &id("c75-cancel-query"),
                &[0, 0, 0], &s.r.owner, 50).await,
                Err(RegisteredRidgeReadoutErrorV1::Readout(RidgeReadoutErrorV1::Binding("operation was durably aborted")))));
            assert!(recovered.version().is_err());
        }
    }
}
