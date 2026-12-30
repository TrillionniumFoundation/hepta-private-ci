//! Actual Native publish/load/predict dispatch with the installed V2 frontier.
//! Fixture notices do not authenticate a production withdrawal distribution.

use std::time::Duration;

use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::DatasetWithdrawalNoticeV1;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use crate::PublishedSharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalPublicationErrorV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;
use crate::intuition_policy::shared_terminal_runtime_tests::training::publication_request;
use crate::intuition_policy::shared_terminal_runtime_tests::training::publication_request_with_predecessors;

#[path = "shared_terminal_source_expiry_test_support.rs"]
mod support;
use support::SourceWindowFixture;
use support::now_ms;

async fn publish(
    fixture: &mut SourceWindowFixture,
    request: &LearningArtifactPublishRequestV1,
) -> PublishedSharedTerminalCandidateV1 {
    let reply = fixture
        .owner
        .execute(
            Request::Publish {
                candidate: Box::new(fixture.candidate.clone()),
                request: Box::new(request.clone()),
            },
            &fixture.capture.fixture.state,
            &fixture.capture.fixture.cancellation,
        )
        .await
        .expect("original Native publication dispatch");
    let Reply::Publication(publication) = reply else {
        panic!("publication reply");
    };
    *publication
}

async fn load(
    fixture: &mut SourceWindowFixture,
    publication: PublishedSharedTerminalCandidateV1,
) -> Result<Reply, Error> {
    let (snapshot, payload) = fixture.files();
    fixture
        .owner
        .execute(
            Request::Load {
                publication: Box::new(publication),
                snapshot,
                payload,
            },
            &fixture.capture.fixture.state,
            &fixture.capture.fixture.cancellation,
        )
        .await
}

async fn predict(
    fixture: &mut SourceWindowFixture,
    model: &SharedTerminalRuntimeModelV1,
) -> Result<Reply, Error> {
    fixture
        .owner
        .execute(
            Request::Predict {
                model: model.clone(),
                sensor: id("source-window-state"),
                action: id("read"),
            },
            &fixture.capture.fixture.state,
            &fixture.capture.fixture.cancellation,
        )
        .await
}

fn withdraw(fixture: &mut SourceWindowFixture, dataset: Digest32) {
    let mut frontier = fixture.owner.artifacts.withdrawal_registry().clone();
    frontier
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("terminal-current-fixture-withdrawal"),
            dataset_digest: dataset,
            source_tombstone_digest: digest("terminal-current-fixture-tombstone"),
            authority_id: id("native-dataset-authority"),
            credential_chain_digest: digest("terminal-current-fixture-credential"),
            signing_key_digest: digest("terminal-current-fixture-key"),
            authority_epoch: 1,
            issued_at: now_ms(),
        })
        .expect("explicit trusted-host withdrawal fixture");
    fixture
        .owner
        .artifacts
        .install_withdrawal_frontier(frontier)
        .expect("same-scope monotonic owner frontier");
}

#[tokio::test]
async fn native_terminal_dataset_withdrawal_refuses_load_and_closes_cached_prediction() {
    let mut fixture =
        SourceWindowFixture::new_with_source_lifetime(Duration::from_secs(/*secs*/ 3_600)).await;
    let request = publication_request(&fixture.candidate, now_ms());
    let publication = publish(&mut fixture, &request).await;
    let ack = publication.receipt().clone();
    let cold = publish(&mut fixture, &request).await;
    let Reply::Loaded(model) = load(&mut fixture, publication)
        .await
        .expect("actual cold files")
    else {
        panic!("model reply");
    };
    let Reply::Prediction(initial) = predict(&mut fixture, &model)
        .await
        .expect("live prediction")
    else {
        panic!("numeric reply");
    };
    assert_eq!(initial.value, FixedQ32::ONE);
    assert_eq!(initial.authority, AuthorityPosture::DENY_ALL);
    let before = fixture.capture.records();
    let registry_before = fixture.owner.artifacts.registry().records().to_vec();
    let dataset = fixture.candidate.artifact().dataset_digest;
    withdraw(&mut fixture, dataset);
    // Memory and Ledger remain current: this is a separate artifact dataset
    // withdrawal, not a Replay revocation or a changed training receipt.
    fixture
        .capture
        .fixture
        .source
        .revalidate_shared_experience(&fixture.capture.source)
        .await
        .expect("original Memory grant remains live");
    fixture
        .capture
        .fixture
        .learning
        .with_writer(|writer| fixture.candidate.revalidate_ledger(writer, now_ms()))
        .expect("actual writer")
        .expect("original bound dataset remains current");
    assert!(matches!(
        load(&mut fixture, cold).await,
        Err(Error::Cell(SharedTerminalCellError::Publication(
            SharedTerminalPublicationErrorV1::Manifest(ArtifactClosureError::WithdrawnDataset)
        )))
    ));
    assert!(matches!(
        predict(&mut fixture, &model).await,
        Err(Error::Cell(SharedTerminalCellError::Publication(
            SharedTerminalPublicationErrorV1::Manifest(ArtifactClosureError::WithdrawnDataset)
        )))
    ));
    assert!(fixture.owner.models.is_empty());
    assert!(matches!(
        predict(&mut fixture, &model).await,
        Err(Error::Binding("model is not resident"))
    ));
    assert_eq!(fixture.capture.records(), before);
    assert_eq!(
        fixture.owner.artifacts.registry().records(),
        registry_before.as_slice()
    );
    assert_eq!(
        fixture
            .owner
            .artifacts
            .acknowledged_publication_receipt(&request)
            .expect("historical ACK"),
        Some(ack)
    );
}

#[tokio::test]
async fn native_terminal_unrelated_withdrawal_preserves_current_load_and_numeric_output() {
    let mut fixture =
        SourceWindowFixture::new_with_source_lifetime(Duration::from_secs(/*secs*/ 3_600)).await;
    let request = publication_request(&fixture.candidate, now_ms());
    let publication = publish(&mut fixture, &request).await;
    let ack = publication.receipt().clone();
    withdraw(&mut fixture, digest("independent-withdrawn-dataset"));
    let Reply::Loaded(model) = load(&mut fixture, publication)
        .await
        .expect("independent source")
    else {
        panic!("model reply");
    };
    let Reply::Prediction(output) = predict(&mut fixture, &model)
        .await
        .expect("valid numeric use")
    else {
        panic!("numeric reply");
    };
    assert_eq!(output.value, FixedQ32::ONE);
    assert_eq!(output.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(fixture.owner.artifacts.registry().records().len(), 1);
    assert_eq!(
        fixture
            .owner
            .artifacts
            .acknowledged_publication_receipt(&request)
            .expect("original ACK"),
        Some(ack)
    );
}

#[tokio::test]
async fn native_terminal_multi_parent_sidecar_is_retained_but_cold_load_is_refused() {
    let mut fixture =
        SourceWindowFixture::new_with_source_lifetime(Duration::from_secs(/*secs*/ 3_600)).await;
    let parents = vec![
        id("artifact:declared-parent-a"),
        id("artifact:declared-parent-b"),
    ];
    let request =
        publication_request_with_predecessors(&fixture.candidate, now_ms(), parents.clone());
    let publication = publish(&mut fixture, &request).await;
    let ack = publication.receipt().clone();
    assert_eq!(
        request
            .admission
            .validated_manifest
            .manifest
            .predecessor_ids,
        parents
    );
    assert_eq!(
        request
            .admission
            .validated_manifest
            .manifest
            .source_dataset_digests,
        [fixture.candidate.artifact().dataset_digest]
    );
    assert_eq!(
        fixture
            .owner
            .artifacts
            .registry()
            .manifest(&fixture.candidate.artifact().artifact_id)
            .expect("original compatibility record")
            .predecessor_id,
        None
    );
    assert!(matches!(
        load(&mut fixture, publication).await,
        Err(Error::Cell(SharedTerminalCellError::Publication(
            SharedTerminalPublicationErrorV1::Binding("compatibility predecessor graph")
        )))
    ));
    assert!(fixture.owner.models.is_empty());
    assert_eq!(fixture.owner.artifacts.registry().records().len(), 1);
    assert_eq!(
        fixture
            .owner
            .artifacts
            .acknowledged_publication_receipt(&request)
            .expect("retained ACK"),
        Some(ack)
    );
}
