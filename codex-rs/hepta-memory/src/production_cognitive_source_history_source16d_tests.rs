use super::*;
use crate::CognitiveSourceHistoryObservationSource16dV1 as History;
use pretty_assertions::assert_eq;

async fn row_counts(store: &CognitiveStore) -> (i64, i64) {
    sqlx::query_as(
        "SELECT (SELECT COUNT(*) FROM source_ledger),
                (SELECT COUNT(*) FROM cognitive_operation_destination_terminal)",
    )
    .fetch_one(&store.pool)
    .await
    .expect("read actual source and terminal rows")
}

#[tokio::test]
async fn source16d_absence_is_read_only_and_never_becomes_current_terminal_proof() {
    let temp = TempDir::new().expect("temp");
    let database = store(&temp).await;
    let owner = database.owner_agent_id().clone();
    let target = CognitiveSourceOutboxTarget::new(
        database.clone(),
        CognitiveAccess::agent_private(owner.clone()),
    )
    .expect("target");
    let operation_id = "operation:source16d-history-absence";
    let (draft, payload) = source_payload(operation_id, b"history-only-observation");
    let intent = operation(&owner, operation_id, &payload, &draft, None);
    let request = direct_request(&intent, payload);
    let before = row_counts(&database).await;

    assert_eq!(
        target.observe_source16d_v1_history(&request).await,
        History::NotApplied
    );
    assert!(matches!(
        target.observe_terminal(&request).await,
        CognitiveSourceTerminalObservation::Indeterminate { .. }
    ));
    assert_eq!(row_counts(&database).await, before);

    let mut substituted = request;
    substituted.operation_subject_id = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2d01".to_string();
    assert!(matches!(
        target.observe_source16d_v1_history(&substituted).await,
        History::Quarantined { .. }
    ));
    assert!(matches!(
        target.observe_terminal(&substituted).await,
        CognitiveSourceTerminalObservation::Quarantined { .. }
    ));
    assert_eq!(row_counts(&database).await, before);
}

#[tokio::test]
async fn source16d_history_reads_the_original_committed_row_without_another_effect() {
    let temp = TempDir::new().expect("temp");
    let database = store(&temp).await;
    let owner = database.owner_agent_id().clone();
    let target = CognitiveSourceOutboxTarget::new(
        database.clone(),
        CognitiveAccess::agent_private(owner.clone()),
    )
    .expect("target");
    let operation_id = "operation:source16d-history-committed";
    let (draft, payload) = source_payload(operation_id, b"actual-committed-history");
    let intent = operation(&owner, operation_id, &payload, &draft, None);
    let request = direct_request(&intent, payload);
    let ProductionTargetOutcome::Committed { receipt } = target.dispatch(request.clone()).await
    else {
        panic!("the original target did not commit");
    };
    let before = row_counts(&database).await;
    assert_eq!(
        target.observe_source16d_v1_history(&request).await,
        History::Applied {
            receipt: receipt.clone()
        }
    );
    assert_eq!(
        target.observe_terminal(&request).await,
        CognitiveSourceTerminalObservation::Applied { receipt }
    );
    assert_eq!(row_counts(&database).await, before);
}
