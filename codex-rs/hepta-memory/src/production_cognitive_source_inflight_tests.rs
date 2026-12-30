use super::*;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;
use tokio::sync::Notify;

struct InFlightLostAckTarget {
    inner: LostAckTarget,
    entered: Notify,
    release: Notify,
    dispatch_calls: AtomicUsize,
}

impl ProductionOutboxTarget for InFlightLostAckTarget {
    fn dispatch<'a>(&'a self, request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        Box::pin(async move {
            self.dispatch_calls.fetch_add(1, Ordering::SeqCst);
            self.entered.notify_one();
            self.release.notified().await;
            self.inner.dispatch(request).await
        })
    }
}

impl crate::FinalUseProductionOutboxTarget for InFlightLostAckTarget {
    fn destination_id(&self) -> &str {
        COGNITIVE_SOURCE_DESTINATION_V1
    }

    fn observe_terminal<'a>(
        &'a self,
        request: &'a ProductionDispatchRequest,
    ) -> ProductionTerminalObservationFuture<'a> {
        crate::FinalUseProductionOutboxTarget::observe_terminal(&self.inner, request)
    }
}

#[tokio::test]
async fn absent_row_during_dispatch_stays_indeterminate_until_commit_is_observed()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let store = store(&temp).await;
    let owner = store.owner_agent_id().clone();
    let writer = ProductionDurableWriter::open(
        store.clone(),
        production_authority(owner.clone()),
        &AllowVerifier,
        "production:cognitive-inflight",
        /*generation*/ 1,
    )
    .await?;
    let real_target = CognitiveSourceOutboxTarget::new(
        store.clone(),
        CognitiveAccess::agent_private(owner.clone()),
    )
    .expect("real target");
    let target = Arc::new(InFlightLostAckTarget {
        inner: LostAckTarget {
            inner: real_target.clone(),
        },
        entered: Notify::new(),
        release: Notify::new(),
        dispatch_calls: AtomicUsize::new(0),
    });
    let issuer = SigningKey::from_bytes(&[92; 32]);
    let dispatcher =
        ProductionFinalUseOutboxDispatcher::attach(final_use(&temp, &issuer), target.clone());

    let operation_id = "operation:cognitive-inflight";
    let (draft, payload) = source_payload(operation_id, b"commit after missing-row observation");
    let intent = operation(
        &owner,
        operation_id,
        &payload,
        &draft,
        /*predecessor*/ None,
    );
    let observation_request = direct_request(&intent, payload.clone());
    let queued = writer
        .prepare_operation(intent, COGNITIVE_SOURCE_TOPIC_V1, &payload)
        .await?;
    let binding = writer
        .final_use_binding(&queued, COGNITIVE_SOURCE_DESTINATION_V1)
        .await?;
    let signed = signed_final_use(&issuer, binding.clone(), "inflight-target-grant");

    let dispatch = async {
        let receipt = dispatcher
            .dispatch(&writer, &signed, &binding, queued)
            .await?;
        Ok::<_, Box<dyn std::error::Error>>(receipt)
    };
    let observe_while_paused = async {
        // The real dispatcher has persisted effect entry, but the real target
        // has not entered its destination transaction. No sleep races this cut.
        target.entered.notified().await;
        let before = writer.status(operation_id).await;
        let absent = real_target.observe_terminal(&observation_request).await;
        let observed = dispatcher.reconcile(&writer, /*limit*/ 1).await;
        let during = writer.status(operation_id).await;
        // Release even if a captured read/reconcile failed. try_join! also
        // drops the other in-scope future on error; no detached task survives.
        target.release.notify_one();
        Ok::<_, Box<dyn std::error::Error>>((before?, absent, observed?, during?))
    };
    let (dispatched, during) = tokio::try_join!(dispatch, observe_while_paused)?;
    assert_eq!(
        during,
        (
            LocalOutcomeState::Indeterminate,
            CognitiveSourceTerminalObservation::NotApplied,
            1,
            LocalOutcomeState::Indeterminate,
        )
    );
    assert_eq!(dispatched.state, LocalOutcomeState::Indeterminate);
    assert_eq!(target.dispatch_calls.load(Ordering::SeqCst), 1);

    let CognitiveSourceTerminalObservation::Applied { receipt } =
        real_target.observe_terminal(&dispatched.request).await
    else {
        return Err("destination commit was not observable".into());
    };
    assert_eq!(dispatcher.reconcile(&writer, /*limit*/ 1).await?, 1);
    assert_eq!(
        writer.status(operation_id).await?,
        LocalOutcomeState::Committed
    );
    let expected = terminal_journal_tests::expected_journal(
        &dispatched.request,
        serde_json::json!({"disposition": "committed", "receipt": receipt}),
    );
    assert_eq!(
        terminal_journal_tests::retained_journal(&store, operation_id).await?,
        expected
    );
    assert_eq!(dispatcher.reconcile(&writer, /*limit*/ 1).await?, 0);
    assert_eq!(target.dispatch_calls.load(Ordering::SeqCst), 1);

    // The coherent read must still distinguish an existing incompatible row.
    let (conflicting_draft, conflicting_payload) =
        source_payload(operation_id, b"same identity, different content");
    let conflicting_intent = operation(
        &owner,
        operation_id,
        &conflicting_payload,
        &conflicting_draft,
        /*predecessor*/ None,
    );
    assert_eq!(
        real_target
            .observe_terminal(&direct_request(&conflicting_intent, conflicting_payload))
            .await,
        CognitiveSourceTerminalObservation::Quarantined {
            reason: "destination source identity exists with different semantics".to_string(),
        }
    );
    Ok(())
}
