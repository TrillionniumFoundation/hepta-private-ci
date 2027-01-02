use super::*;
use crate::production_writer::ProductionTargetDisposition;
use pretty_assertions::assert_eq;

#[derive(Clone, Debug)]
struct NativeBoundaryTarget {
    inner: CognitiveSourceOutboxTarget,
}

impl ProductionOutboxTarget for NativeBoundaryTarget {
    fn dispatch<'a>(&'a self, request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        Box::pin(async move {
            let (draft, _) = self.inner.decode_request(&request).expect("valid request");
            let mut write = CognitiveSourceWriteTransaction::begin(&self.inner.store)
                .await
                .expect("source transaction");
            self.inner
                .store
                .append_source_tx(write.transaction.transaction(), &self.inner.access, &draft)
                .await
                .expect("stage the source before the boundary failure");
            let staged: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM source_ledger")
                .fetch_one(write.transaction.connection())
                .await
                .expect("staged source count");
            assert_eq!(staged, 1);

            // Source append is not native yet. Inject the error into the same
            // outcome mapping and owned settlement used by the real destination,
            // after a real SQLite write has been staged.
            let outcome = CognitiveSourceOutboxTarget::append_error_outcome(
                CognitiveStoreError::NativeBoundary(
                    "native revision reply width differs".to_string(),
                ),
            );
            match write.settle(/*commit*/ false).await {
                Ok(()) => outcome,
                Err(reason) => ProductionTargetOutcome::Indeterminate { reason },
            }
        })
    }
}

impl FinalUseProductionOutboxTarget for NativeBoundaryTarget {
    fn destination_id(&self) -> &str {
        COGNITIVE_SOURCE_DESTINATION_V1
    }
}

#[tokio::test]
async fn native_boundary_rolls_back_source_and_keeps_final_use_writer_owned() {
    let temp = TempDir::new().expect("temp");
    let store = store(&temp).await;
    let owner = store.owner_agent_id().clone();
    let authority = production_authority(owner.clone());
    let lease_id = "production:h4:native-boundary";
    let writer = ProductionDurableWriter::open(
        store.clone(),
        authority.clone(),
        &AllowVerifier,
        lease_id,
        /*generation*/ 1,
    )
    .await
    .expect("production writer");
    let real_target = CognitiveSourceOutboxTarget::new(
        store.clone(),
        CognitiveAccess::agent_private(owner.clone()),
    )
    .expect("real target");
    let target = Arc::new(NativeBoundaryTarget {
        inner: real_target.clone(),
    });
    let issuer = SigningKey::from_bytes(&[92; 32]);
    let dispatcher = ProductionFinalUseOutboxDispatcher::attach(final_use(&temp, &issuer), target);
    let operation_id = "operation:cognitive-native-boundary";
    let (draft, payload) = source_payload(operation_id, b"must-not-be-committed");
    let queued = writer
        .prepare_operation(
            operation(
                &owner,
                operation_id,
                &payload,
                &draft,
                /*predecessor*/ None,
            ),
            COGNITIVE_SOURCE_TOPIC_V1,
            &payload,
        )
        .await
        .expect("atomic prepare and outbox");
    let lease_before = store
        .inspect_local_lease_head(lease_id)
        .await
        .expect("lease");
    assert_eq!(
        lease_before.disposition,
        crate::LocalLeaseHeadDisposition::Active
    );
    let binding = writer
        .final_use_binding(&queued, COGNITIVE_SOURCE_DESTINATION_V1)
        .await
        .expect("canonical binding");
    let signed = signed_final_use(&issuer, binding.clone(), "native-boundary-grant");
    let dispatched = dispatcher
        .dispatch(&writer, &signed, &binding, queued)
        .await
        .expect("indeterminate native boundary receipt");

    assert_eq!(
        (
            dispatched.state,
            dispatched.target_disposition,
            dispatched.target_receipt.as_deref(),
            dispatched.target_reason.as_deref(),
            dispatched.external_effect,
        ),
        (
            LocalOutcomeState::Indeterminate,
            ProductionTargetDisposition::Indeterminate,
            None,
            Some(
                "cognitive native execution failed integrity validation: native revision reply width differs"
            ),
            false,
        )
    );
    assert_eq!(
        real_target.observe_terminal(&dispatched.request).await,
        CognitiveSourceTerminalObservation::Indeterminate {
            reason: "destination has no terminal proof for this operation".to_string(),
        }
    );
    let retained_rows: (i64, i64) = sqlx::query_as(
        "SELECT (SELECT COUNT(*) FROM source_ledger),
                (SELECT COUNT(*) FROM cognitive_operation_destination_terminal)",
    )
    .fetch_one(&store.pool)
    .await
    .expect("rolled-back source and terminal proof counts");
    assert_eq!(retained_rows, (0, 0));
    assert_eq!(
        writer
            .status(operation_id)
            .await
            .expect("durable operation status"),
        LocalOutcomeState::Indeterminate
    );
    assert_eq!(
        store
            .inspect_local_lease_head(lease_id)
            .await
            .expect("lease"),
        lease_before
    );
    assert!(matches!(
        ProductionDurableWriter::open(
            store,
            authority,
            &AllowVerifier,
            lease_id,
            /*generation*/ 1,
        )
        .await,
        Err(crate::ProductionWriterError::WriterBusy)
    ));
}
