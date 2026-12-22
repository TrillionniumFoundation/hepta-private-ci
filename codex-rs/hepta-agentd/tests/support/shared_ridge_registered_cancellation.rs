//! Cancellation is observed in a real SQLx worker after the actual journal
//! append, not by timer/sleep or a production test-only pause.
use super::*;
use tracing::instrument::WithSubscriber;
use tracing_subscriber::prelude::*;

#[derive(Clone)]
pub(super) struct AfterAppend {
    pub(super) inner: WorkerPhaseObserver,
    pub(super) journal: PathBuf,
    pub(super) previous_bytes: u64,
}
impl<S> tracing_subscriber::Layer<S> for AfterAppend
where
    S: tracing::Subscriber + for<'a> tracing_subscriber::registry::LookupSpan<'a>,
{
    fn on_enter(&self, id: &tracing::span::Id, context: tracing_subscriber::layer::Context<'_, S>) {
        if fs::metadata(&self.journal).is_ok_and(|m| m.len() > self.previous_bytes) {
            self.inner.on_enter(id, context);
        }
    }
}

#[tokio::test]
async fn cancelled_adoption_keeps_commit_and_cancelled_g3_forward_recovers_as_aborted() {
    for cancel_adoption in [true, false] {
        let mut r = Ready::new(500).await;
        let files = Files::new();
        let (slot, identity, publish, _) = published(&mut r, &files).await;
        let mut registered = r
            .host
            .register_ridge_readout_owner_v1(
                slot,
                &r.experiment.owner,
                native::selector(&r.publication.config.trust, native::selector_key()),
                &r.owner,
                50,
            )
            .await
            .unwrap();
        let expected = registered.registration_identity().clone();
        let mut restored = Some(cold(&r, &files, &identity, &publish).await);
        if !cancel_adoption {
            registered
                .adopt_g3_v1(
                    &registered.version().unwrap(),
                    id("cancel-test-adoption"),
                    restored.take().unwrap(),
                    native::selection(&r, &publish),
                    &r.owner,
                    50,
                )
                .await
                .unwrap();
        }
        let version = registered.version().unwrap();
        let journal = files.root.path().join("journal");
        let previous_bytes = fs::metadata(&journal).unwrap().len();
        let observer = WorkerPhaseObserver::new("hepta.ridge.descendant.authorized_source");
        let release = observer.release_guard();
        let subscriber = tracing_subscriber::registry().with(AfterAppend {
            inner: observer.clone(),
            journal,
            previous_bytes,
        });
        {
            let future = async {
                if cancel_adoption {
                    registered
                        .adopt_g3_v1(
                            &version,
                            id("cancel-test-adoption"),
                            restored.take().unwrap(),
                            native::selection(&r, &publish),
                            &r.owner,
                            50,
                        )
                        .await
                        .map(|_| ())
                } else {
                    registered
                        .execute_v1(
                            &version,
                            id("cancel-test-forward"),
                            id("cancel-test-query"),
                            &[0, 0, 0],
                            &r.owner,
                            50,
                        )
                        .await
                        .map(|_| ())
                }
            }
            .with_subscriber(subscriber);
            tokio::pin!(future);
            tokio::select! {
                biased;
                _ = observer.notify.notified() => {},
                result = &mut future => panic!("must cancel inside actual post-append owner reads, success={}", result.is_ok()),
            }
        }
        observer.assert_observed();
        drop(release);
        assert!(registered.version().is_err());
        let committed = registered
            .adoption_receipt(&id("cancel-test-adoption"))
            .unwrap();
        let before = registered.history();
        assert_eq!(
            before.records.last().unwrap().kind,
            if cancel_adoption {
                RidgeReadoutRecordKindV1::AdoptedG3
            } else {
                RidgeReadoutRecordKindV1::Begin
            }
        );
        drop(registered);
        let mut recovered = r
            .host
            .reopen_registered_ridge_readout_g3_v1(
                &expected,
                cold(&r, &files, &identity, &publish).await,
                files.handles(),
                &r.experiment.owner,
                native::selector(&r.publication.config.trust, native::selector_key()),
                &r.owner,
                50,
            )
            .await
            .unwrap();
        assert_eq!(
            recovered.adoption_receipt(&id("cancel-test-adoption")),
            Some(committed)
        );
        let after = recovered.history();
        let tail = &after.records[before.records.len()..];
        assert_eq!(
            tail.iter().map(|r| r.kind.clone()).collect::<Vec<_>>(),
            if cancel_adoption {
                vec![RidgeReadoutRecordKindV1::EpochAdvance]
            } else {
                vec![
                    RidgeReadoutRecordKindV1::Aborted,
                    RidgeReadoutRecordKindV1::EpochAdvance,
                ]
            }
        );
        let version = recovered.version().unwrap();
        let result = recovered
            .execute_v1(
                &version,
                id("after-cancel-forward"),
                id("after-cancel-query"),
                &[0, 0, 0],
                &r.owner,
                50,
            )
            .await
            .unwrap();
        assert_eq!(result.output.head_digest, version.head_digest());
        if !cancel_adoption {
            assert!(
                recovered
                    .readback_v1(
                        &id("cancel-test-forward"),
                        &id("cancel-test-query"),
                        &[0, 0, 0],
                        &r.owner,
                        50
                    )
                    .await
                    .is_err()
            );
            assert!(recovered.version().is_err());
        }
    }
}
