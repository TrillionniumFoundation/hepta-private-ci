//! Existing actor, original durable ledgers and real artifact publication.
//! Independent fixture signatures supply the targets; no provider is invoked.

use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use crate::SharedRetrievalDatasetEvidenceV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalPublicationErrorV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use super::super::super::training::publication_request;
use super::support::RetrievalCapture;

#[path = "shared_terminal_retrieval_candidate_test_support.rs"]
mod support;
use support::append_targets;
use support::freeze;
use support::freeze_request;
use support::id;
use support::now;
use support::profile;
use support::publish_and_load;
use support::source_bindings;
use support::source_bindings_from;
use support::train;
use support::train_request;

#[path = "shared_terminal_retrieval_restore_tests.rs"]
mod restore;

#[tokio::test]
async fn original_owners_to_retrieval_dataset_candidate_publication_load_and_readonly_predictions()
{
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let before = fixture.bytes();
    let dataset = freeze(&fixture, relations).await;
    let source_bindings = source_bindings(&fixture, &dataset);
    let candidate = train(&fixture, dataset.clone()).await;
    let Reply::Candidate(original) = fixture
        .capture
        .fixture
        .handle
        .call(Request::TrainBound {
            policy_id: fixture.capture.source.policy_id().clone(),
            dataset: Box::new(dataset.dataset().clone()),
            profile: profile(),
            source_bindings,
        })
        .await
        .expect("unchanged explicitly requested ordinary candidate path")
    else {
        panic!("ordinary candidate");
    };
    assert_eq!(
        encode_tabular_payload_v1(candidate.artifact()).expect("retrieval payload"),
        encode_tabular_payload_v1(original.artifact()).expect("original terminal-profile payload")
    );
    assert_ne!(candidate.source_use_digest(), original.source_use_digest());
    assert!(matches!(
        fixture
            .capture
            .fixture
            .learning
            .with_writer(|writer| candidate.revalidate_ledger(writer, now()))
            .expect("original learning owner"),
        Err(SharedTerminalCellError::Binding(
            "retrieval candidate requires original retrieval owner"
        ))
    ));
    assert!(matches!(
        fixture
            .capture
            .fixture
            .handle
            .call(Request::Publish {
                candidate: candidate.clone(),
                request: Box::new(publication_request(&original, now())),
            })
            .await,
        Err(Error::Cell(SharedTerminalCellError::Publication(
            SharedTerminalPublicationErrorV1::Binding("candidate lineage")
        )))
    ));
    let (model, _, _) = publish_and_load(&fixture, &candidate).await;
    for (action, expected) in [("read", FixedQ32::ONE), ("abstain", FixedQ32::ZERO)] {
        let Reply::Prediction(prediction) = fixture
            .capture
            .fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: id("native-qualified-state"),
                action: id(action),
            })
            .await
            .expect("current read-only product prediction")
        else {
            panic!("prediction reply");
        };
        assert_eq!(
            (prediction.value, prediction.authority),
            (expected, AuthorityPosture::DENY_ALL)
        );
    }
    assert_eq!(fixture.bytes(), before);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn incomplete_outcome_relations_or_generator_attestations_cannot_train() {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let before = fixture.bytes();
    assert!(
        fixture
            .capture
            .fixture
            .handle
            .call(freeze_request(&fixture, vec![relations[0].clone()]))
            .await
            .is_err()
    );
    assert!(
        fixture
            .capture
            .fixture
            .handle
            .call(freeze_request(
                &fixture,
                vec![relations[0].clone(), relations[0].clone()]
            ))
            .await
            .is_err()
    );
    let dataset = freeze(&fixture, relations).await;
    let bindings = source_bindings(&fixture, &dataset);
    for incomplete in [
        Vec::new(),
        vec![bindings[0].clone()],
        vec![bindings[0].clone(), bindings[0].clone()],
    ] {
        assert!(
            fixture
                .capture
                .fixture
                .handle
                .call(Request::TrainRetrievalBound {
                    policy_id: fixture.capture.source.policy_id().clone(),
                    dataset: dataset.clone(),
                    profile: profile(),
                    source_bindings: incomplete,
                })
                .await
                .is_err()
        );
    }
    assert_eq!(fixture.bytes(), before);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn fresh_generator_attestation_does_not_replace_the_original_capture_source_revision() {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let dataset = freeze(&fixture, relations).await;
    let before = fixture.bytes();
    let mut grant = fixture.capture.grant.clone();
    grant.expires_at_unix_seconds += 1;
    let source = fixture
        .capture
        .fixture
        .source
        .grant_shared_experience(
            &fixture.capture.access,
            &grant,
            fixture.capture.source.policy_revision(),
        )
        .await
        .expect("actual Memory policy revision change");
    assert_eq!(source.policy_id(), fixture.capture.source.policy_id());
    assert_ne!(
        source.policy_revision(),
        fixture.capture.source.policy_revision()
    );
    let source_bindings = source_bindings_from(&fixture, &dataset, &source);
    assert!(matches!(
        fixture
            .capture
            .fixture
            .handle
            .call(Request::TrainRetrievalBound {
                policy_id: source.policy_id().clone(),
                dataset,
                profile: profile(),
                source_bindings,
            })
            .await,
        Err(Error::Cell(SharedTerminalCellError::Binding(
            "retrieval capture current Replay source"
        )))
    ));
    assert_eq!(fixture.bytes(), before);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn memory_withdrawal_between_freeze_and_training_refuses_the_candidate() {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let dataset = freeze(&fixture, relations).await;
    let request = train_request(&fixture, dataset);
    let before = fixture.bytes();
    fixture
        .capture
        .fixture
        .source
        .revoke_shared_experience(&fixture.capture.access, &fixture.capture.source)
        .await
        .expect("actual Memory policy revocation");
    assert!(fixture.capture.fixture.handle.call(request).await.is_err());
    assert_eq!(fixture.bytes(), before);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn actual_retrieval_witness_failure_closes_the_model_and_keeps_its_publication_receipt() {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let dataset = freeze(&fixture, relations).await;
    let candidate = train(&fixture, dataset).await;
    let (model, acknowledged, request) = publish_and_load(&fixture, &candidate).await;
    fixture.fail_retrieval_witness_with_real_append();
    let after_fault = fixture.bytes();
    assert!(
        fixture
            .capture
            .fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: id("native-qualified-state"),
                action: id("read"),
            })
            .await
            .is_err()
    );
    assert!(matches!(
        fixture
            .capture
            .fixture
            .handle
            .call(Request::Predict {
                model,
                sensor: id("native-qualified-state"),
                action: id("read"),
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    let error = fixture
        .capture
        .fixture
        .handle
        .call(Request::Publish {
            candidate,
            request: Box::new(request),
        })
        .await
        .err()
        .expect("failed owner cannot issue a new usable publication handle");
    let Some(Recovery::PublicationAcknowledged(receipt)) = error.recovery() else {
        panic!("original durable publication ACK must remain recoverable");
    };
    assert_eq!(receipt, acknowledged);
    assert_eq!(fixture.bytes(), after_fault);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn memory_withdrawal_after_loading_invalidates_all_clones_of_the_retrieval_model() {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let dataset = freeze(&fixture, relations).await;
    let candidate = train(&fixture, dataset).await;
    let (model, _, _) = publish_and_load(&fixture, &candidate).await;
    let before = fixture.bytes();
    fixture
        .capture
        .fixture
        .source
        .revoke_shared_experience(&fixture.capture.access, &fixture.capture.source)
        .await
        .expect("Memory revocation after loading");
    assert!(
        fixture
            .capture
            .fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: id("native-qualified-state"),
                action: id("read"),
            })
            .await
            .is_err()
    );
    assert!(matches!(
        fixture
            .capture
            .fixture
            .handle
            .call(Request::Predict {
                model,
                sensor: id("native-qualified-state"),
                action: id("read"),
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    assert_eq!(fixture.bytes(), before);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn oversized_relation_batches_are_refused_before_owner_queue_admission() {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let before = fixture.bytes();
    let evaluator = fixture.capture.fixture.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        b"unused bounded-request admission fixture",
    );
    for claims in [Vec::new(), vec![relations[0].clone(); 129]] {
        assert!(matches!(
            SharedRetrievalDatasetEvidenceV1::new(evaluator.clone(), claims),
            Err(SharedTerminalCellError::Binding(
                "retrieval dataset relation count"
            ))
        ));
    }
    assert_eq!(fixture.bytes(), before);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
