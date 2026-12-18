//! Actual SQLite/kernel recovery; modeled terminal observations are not learning
//! efficacy, independent evaluation, or production authority evidence.
use super::*;
use crate::CircuitCommandV2;
use crate::CircuitEventV2;
use crate::circuit_runtime_tests::completion;
use crate::circuit_runtime_tests::definition;
use crate::circuit_runtime_tests::digest;
use crate::circuit_runtime_tests::fence;
use crate::circuit_runtime_tests::start;
use pretty_assertions::assert_eq;

async fn store() -> Result<(tempfile::TempDir, AutomationStore), Box<dyn std::error::Error>> {
    let root = tempfile::tempdir()?;
    let store = AutomationStore::open_root(
        root.path().canonicalize()?.join("automation"),
        fence(/*generation*/ 1)?.owner_agent_id,
    )
    .await?;
    Ok((root, store))
}

async fn terminal(
    store: &AutomationStore,
    id: &str,
) -> Result<CircuitCommittedTraceV2, Box<dyn std::error::Error>> {
    let mut input = start();
    input.run_id = id.into();
    let mut receipt = store
        .create_bounded_circuit_run(&definition(), &input, &fence(/*generation*/ 1)?)
        .await?;
    let mut event = CircuitEventV2::Advance { quantum: 1 };
    for index in 0..3 {
        receipt = store
            .apply_bounded_circuit_command(&CircuitCommandV2 {
                run_id: id.into(),
                command_id: format!("step-{index}"),
                fence: fence(/*generation*/ 1)?,
                expected_revision: receipt.run.revision(),
                now_ms: 11 + index,
                event,
            })
            .await?;
        event = if index == 0 {
            CircuitEventV2::Complete {
                completion: completion(&receipt.dispatches[0], &["done"], "observed-result"),
            }
        } else {
            CircuitEventV2::Advance { quantum: 1 }
        };
    }
    Ok(store
        .bounded_circuit_committed_trace(id)
        .await?
        .ok_or("terminal run")?)
}

#[tokio::test]
async fn completion_claim_and_ack_survive_reopen_without_releasing_delivery()
-> Result<(), Box<dyn std::error::Error>> {
    let (_root, store) = store().await?;
    let trace = terminal(&store, "outbox-run").await?;
    let intent = store
        .enqueue_circuit_learning(&trace, digest("objective"))
        .await
        .unwrap();
    assert_eq!(
        store
            .enqueue_circuit_learning(&trace, digest("objective"))
            .await
            .unwrap(),
        intent
    );
    assert!(
        store
            .enqueue_circuit_learning(&trace, digest("other-objective"))
            .await
            .is_err()
    );
    let request = digest("exact-request-and-owners");
    assert!(
        store
            .acknowledge_circuit_learning(&intent, &request, &digest("head"))
            .await
            .is_err()
    );
    assert!(
        store
            .claim_circuit_learning(&intent, &request)
            .await
            .unwrap()
    );
    let path = store.path().parent().unwrap().to_path_buf();
    let owner = store.owner_agent_id().clone();
    store.close().await;
    drop(store);
    let reopened = AutomationStore::open_root(path, owner).await.unwrap();
    assert!(
        !reopened
            .claim_circuit_learning(&intent, &request)
            .await
            .unwrap(),
        "claimed-before-submit crash must only read back"
    );
    assert!(
        reopened
            .claim_circuit_learning(&intent, &digest("changed-request"))
            .await
            .is_err()
    );
    assert_eq!(
        reopened
            .pending_circuit_learning(/*limit*/ 1)
            .await
            .unwrap()
            .len(),
        1
    );
    reopened
        .acknowledge_circuit_learning(&intent, &request, &digest("head"))
        .await
        .unwrap();
    reopened
        .acknowledge_circuit_learning(&intent, &request, &digest("head"))
        .await
        .unwrap();
    assert!(
        reopened
            .acknowledge_circuit_learning(&intent, &request, &digest("other-head"))
            .await
            .is_err()
    );
    assert!(
        !reopened
            .claim_circuit_learning(&intent, &request)
            .await
            .unwrap()
    );
    assert!(
        reopened
            .pending_circuit_learning(/*limit*/ 1)
            .await
            .unwrap()
            .is_empty()
    );
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn full_queue_preserves_existing_operation_and_corrupt_history_is_rejected()
-> Result<(), Box<dyn std::error::Error>> {
    let (_root, store) = store().await?;
    for index in 0..MAX_RECORDS {
        let trace = terminal(&store, &format!("bounded-{index}")).await?;
        store
            .enqueue_circuit_learning(&trace, digest("objective"))
            .await
            .unwrap();
    }
    let overflow = terminal(&store, "overflow").await?;
    assert!(matches!(
        store
            .enqueue_circuit_learning(&overflow, digest("objective"))
            .await,
        Err(Error::Capacity)
    ));
    let original = store
        .bounded_circuit_committed_trace("bounded-0")
        .await
        .unwrap()
        .unwrap();
    let intent = store
        .enqueue_circuit_learning(&original, digest("objective"))
        .await
        .unwrap();
    let request = digest("retained-request");
    let head = digest("retained-head");
    assert!(matches!(
        store
            .retire_acknowledged_circuit_learning(&intent, &request, &head)
            .await,
        Err(Error::Conflict)
    ));
    assert!(
        store
            .claim_circuit_learning(&intent, &request)
            .await
            .unwrap()
    );
    assert!(matches!(
        store
            .retire_acknowledged_circuit_learning(&intent, &request, &head)
            .await,
        Err(Error::Conflict)
    ));
    store
        .acknowledge_circuit_learning(&intent, &request, &head)
        .await
        .unwrap();
    assert!(
        matches!(
            store
                .enqueue_circuit_learning(&overflow, digest("objective"))
                .await,
            Err(Error::Capacity)
        ),
        "ACK alone must not retire an identity"
    );
    store
        .retire_acknowledged_circuit_learning(&intent, &request, &head)
        .await
        .unwrap();
    store
        .enqueue_circuit_learning(&overflow, digest("objective"))
        .await
        .unwrap();
    assert_eq!(
        store
            .enqueue_circuit_learning(&original, digest("objective"))
            .await
            .unwrap(),
        intent
    );
    assert!(
        !store
            .claim_circuit_learning(&intent, &request)
            .await
            .unwrap()
    );
    assert_eq!(
        store
            .pending_circuit_learning(/*limit*/ 64)
            .await
            .unwrap()
            .len(),
        64
    );
    assert!(matches!(
        store.pending_circuit_learning(/*limit*/ 65).await,
        Err(Error::Capacity)
    ));
    sqlx::query("UPDATE bounded_circuit_v2_runs SET last_event_digest = 'ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff' WHERE run_id = 'bounded-0'").execute(store.taskflow_pool()).await.unwrap();
    assert!(store.circuit_learning_delivery("bounded-0").await.is_err());
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn retired_ack_remains_exact_and_readable_after_reopen()
-> Result<(), Box<dyn std::error::Error>> {
    let (_root, store) = store().await?;
    let trace = terminal(&store, "retired-run").await?;
    let intent = store
        .enqueue_circuit_learning(&trace, digest("objective"))
        .await
        .unwrap();
    let request = digest("request");
    let head = digest("head");
    assert!(
        store
            .claim_circuit_learning(&intent, &request)
            .await
            .unwrap()
    );
    store
        .acknowledge_circuit_learning(&intent, &request, &head)
        .await
        .unwrap();
    let original = store
        .circuit_learning_delivery("retired-run")
        .await
        .unwrap()
        .unwrap();
    store
        .retire_acknowledged_circuit_learning(&intent, &request, &head)
        .await
        .unwrap();
    let path = store.path().parent().unwrap().to_path_buf();
    let owner = store.owner_agent_id().clone();
    store.close().await;
    drop(store);
    let reopened = AutomationStore::open_root(path, owner).await.unwrap();
    assert_eq!(
        reopened
            .circuit_learning_delivery("retired-run")
            .await
            .unwrap(),
        Some(original)
    );
    assert_eq!(
        reopened
            .enqueue_circuit_learning(&trace, digest("objective"))
            .await
            .unwrap(),
        intent
    );
    assert!(
        !reopened
            .claim_circuit_learning(&intent, &request)
            .await
            .unwrap()
    );
    reopened
        .retire_acknowledged_circuit_learning(&intent, &request, &head)
        .await
        .unwrap();
    assert!(matches!(
        reopened
            .retire_acknowledged_circuit_learning(&intent, &digest("other-request"), &head)
            .await,
        Err(Error::Conflict)
    ));
    assert!(matches!(
        reopened
            .retire_acknowledged_circuit_learning(&intent, &request, &digest("other-head"))
            .await,
        Err(Error::Conflict)
    ));
    assert!(
        reopened
            .acknowledge_circuit_learning(&intent, &request, &digest("other-head"))
            .await
            .is_err()
    );
    assert!(
        reopened
            .claim_circuit_learning(&intent, &digest("other-request"))
            .await
            .is_err()
    );
    assert!(
        reopened
            .pending_circuit_learning(/*limit*/ 64)
            .await
            .unwrap()
            .is_empty()
    );
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn unfinished_computation_cannot_enter_learning_queue()
-> Result<(), Box<dyn std::error::Error>> {
    let (_root, store) = store().await?;
    store
        .create_bounded_circuit_run(&definition(), &start(), &fence(/*generation*/ 1)?)
        .await
        .unwrap();
    let trace = store
        .bounded_circuit_committed_trace("run-1")
        .await
        .unwrap()
        .unwrap();
    assert!(
        store
            .enqueue_circuit_learning(&trace, digest("objective"))
            .await
            .is_err()
    );
    assert!(
        store
            .pending_circuit_learning(/*limit*/ 1)
            .await
            .unwrap()
            .is_empty()
    );
    store.close().await;
    Ok(())
}
