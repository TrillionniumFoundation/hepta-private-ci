//! Historical bytes cross a real owner shutdown, then current owners re-admit
//! them through the existing actor. No candidate or model is deserialized.

use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_ledger::MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1;
use pretty_assertions::assert_eq;

use crate::SharedRetrievalDatasetHistoryV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use super::RetrievalCapture;
use super::append_targets;
use super::freeze;
use super::now;
use super::profile;
use super::source_bindings;
use super::train;

#[path = "shared_terminal_retrieval_publication_restore_tests.rs"]
mod publication;
#[path = "shared_terminal_retrieval_restore_test_support.rs"]
mod support;
use support::cold_reopen;

fn restore_request(fixture: &RetrievalCapture, bytes: &[u8]) -> Request {
    Request::RestoreRetrieval {
        policy_id: fixture.capture.source.policy_id().clone(),
        history: Box::new(
            SharedRetrievalDatasetHistoryV1::decode(bytes)
                .expect("only bounded historical claims, not a current receipt"),
        ),
    }
}

#[tokio::test]
async fn cold_dataset_restore_reopens_both_owners_and_trains_with_original_signed_relations() {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let dataset = freeze(&fixture, relations).await;
    let bytes = dataset.export_history().expect("bounded historical export");
    let original_dataset = dataset.dataset().clone();
    let lineage = dataset.lineage_digest();
    let bindings = source_bindings(&fixture, &dataset);
    let candidate = train(&fixture, dataset.clone()).await;
    let payload = encode_tabular_payload_v1(candidate.artifact()).expect("original training");
    let source_use = candidate.source_use_digest();
    drop((dataset, candidate));
    let mut fixture = cold_reopen(fixture, task, true).await;
    let physical = fixture.bytes();
    let task = fixture.capture.fixture.start();
    let Reply::RetrievalDataset(dataset) = fixture
        .capture
        .fixture
        .handle
        .call(restore_request(&fixture, &bytes))
        .await
        .expect("fresh two-owner admission")
    else {
        panic!("restored dataset");
    };
    assert_eq!(dataset.dataset(), &original_dataset);
    assert_eq!(dataset.lineage_digest(), lineage);
    assert_eq!(
        dataset.export_history().expect("original historical bytes"),
        bytes
    );
    let Reply::Candidate(candidate) = fixture
        .capture
        .fixture
        .handle
        .call(Request::TrainRetrievalBound {
            policy_id: fixture.capture.source.policy_id().clone(),
            dataset,
            profile: profile(),
            source_bindings: bindings,
        })
        .await
        .expect("fresh training with original Generator and Observer evidence")
    else {
        panic!("trained candidate");
    };
    assert_eq!(
        encode_tabular_payload_v1(candidate.artifact()).expect("new payload"),
        payload
    );
    assert_eq!(candidate.source_use_digest(), source_use);
    assert!(candidate.requires_retrieval_owner());
    assert_eq!(fixture.bytes(), physical);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_history_refuses_a_root_authenticated_observer_revocation() {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let dataset = freeze(&fixture, relations).await;
    let bytes = dataset.export_history().expect("historical export");
    drop(dataset);
    let mut fixture = cold_reopen(fixture, task, true).await;
    fixture
        .capture
        .fixture
        .learning
        .with_writer(|writer| {
            fixture
                .capture
                .fixture
                .signing
                .revoke_observer(writer, now())
        })
        .expect("same owner mutex")
        .expect("actual signed successor trust");
    let physical = fixture.bytes();
    let task = fixture.capture.fixture.start();
    assert!(matches!(
        fixture
            .capture
            .fixture
            .handle
            .call(restore_request(&fixture, &bytes))
            .await,
        Err(Error::Cell(SharedTerminalCellError::Ledger(_)))
    ));
    assert_eq!(fixture.bytes(), physical);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_history_refuses_memory_revocation_before_fresh_owner_admission() {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let dataset = freeze(&fixture, relations).await;
    let bytes = dataset.export_history().expect("historical export");
    drop(dataset);
    let mut fixture = cold_reopen(fixture, task, true).await;
    fixture
        .capture
        .fixture
        .source
        .revoke_shared_experience(&fixture.capture.access, &fixture.capture.source)
        .await
        .expect("actual current Memory policy revocation");
    let physical = fixture.bytes();
    let task = fixture.capture.fixture.start();
    assert!(
        fixture
            .capture
            .fixture
            .handle
            .call(restore_request(&fixture, &bytes))
            .await
            .is_err()
    );
    assert_eq!(fixture.bytes(), physical);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_history_requires_the_original_configured_retrieval_owner_without_fallback() {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let dataset = freeze(&fixture, relations).await;
    let bytes = dataset.export_history().expect("historical export");
    drop(dataset);
    // This withdraws owner configuration, not a Ledger row. Actual row
    // revocation after recovery is covered by the original B3 Ledger fixture.
    let mut fixture = cold_reopen(fixture, task, false).await;
    let physical = fixture.bytes();
    let task = fixture.capture.fixture.start();
    assert!(matches!(
        fixture
            .capture
            .fixture
            .handle
            .call(restore_request(&fixture, &bytes))
            .await,
        Err(Error::Cell(SharedTerminalCellError::Binding(
            "retrieval dataset owner not configured"
        )))
    ));
    assert_eq!(fixture.bytes(), physical);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn corrupt_trailing_or_oversize_history_cannot_construct_a_queued_restore() {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let dataset = freeze(&fixture, relations).await;
    let bytes = dataset.export_history().expect("original history");
    let physical = fixture.bytes();
    let mut corrupt = bytes.clone();
    let middle = corrupt.len() / 2;
    corrupt[middle] ^= 1;
    assert!(SharedRetrievalDatasetHistoryV1::decode(&corrupt).is_err());
    let mut trailing = bytes.clone();
    trailing.push(0);
    assert!(SharedRetrievalDatasetHistoryV1::decode(&trailing).is_err());
    assert!(SharedRetrievalDatasetHistoryV1::decode(&bytes[..bytes.len() - 1]).is_err());
    assert!(matches!(
        SharedRetrievalDatasetHistoryV1::decode(&vec![
            0;
            MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1 + 1
        ]),
        Err(SharedTerminalCellError::Binding(
            "retrieval history byte bound"
        ))
    ));
    assert_eq!(fixture.bytes(), physical);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
