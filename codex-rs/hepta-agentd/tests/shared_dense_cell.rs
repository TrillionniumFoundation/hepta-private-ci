#![allow(
    clippy::unwrap_used,
    reason = "native owner integration assertions must fail immediately"
)]

use codex_hepta_agentd::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[path = "support/terminal_cell_recovery.rs"]
mod ledger_recovery;
#[path = "support/terminal_cell_owner.rs"]
mod ledger_support;
#[path = "support/shared_dense_source.rs"]
mod source_support;
#[path = "support/shared_dense_cell.rs"]
mod support;
use ledger_support::digest;
use ledger_support::id;
use source_support::Fixture;
use source_support::Q;
use source_support::SourceFixture;
use source_support::collect;
use source_support::document;
use source_support::freeze;
use source_support::receiver_id;

fn dense_purpose() -> SharedExperiencePurposeV1 {
    SharedExperiencePurposeV1::Replay {
        parameter_scope: shared_dense_parameter_scope_v1(&id("cell")),
        artifact_consumer: receiver_id(),
    }
}

#[tokio::test]
async fn actual_shared_source_updates_native_parent_through_owner_and_replays_exactly() {
    for objective in [
        CellHeadUpdateObjectiveV1::Ridge,
        CellHeadUpdateObjectiveV1::ParentOutputAnchors {
            anchor_weight: 0.01,
        },
    ] {
        let mut doc = document();
        let mut admission = support::admission();
        doc.encoder_digest = admission.parent.head().encoder_digest().into_array();
        let mut values = vec![0, 1 << 32, 0];
        if matches!(
            objective,
            CellHeadUpdateObjectiveV1::ParentOutputAnchors { .. }
        ) {
            doc.rows.push(SharedDenseSourceRowV1 {
                episode_id: "dense-3.episode".into(),
                run_snapshot_digest: digest("run-snapshot").into_array(),
                role: SharedDenseRowRoleV1::ParentAnchor,
                input_features_q24: vec![-3 * Q / 4],
            });
            values.push(0);
        }
        let source =
            SourceFixture::new(serde_json::to_string(&doc).unwrap(), dense_purpose()).await;
        let fixture = Fixture::new();
        let mut ledger = fixture.writer();
        collect(
            &mut ledger,
            &doc,
            source
                .granted
                .source_support_digest()
                .as_str()
                .parse()
                .unwrap(),
            &values,
        );
        let data = freeze(&ledger);
        let frontier = ledger.witness_frontier().unwrap();
        drop(ledger);
        let ledger = fixture.recover_writer(/*limit*/ 64, frontier);
        admission.objective = objective;
        let registry = support::registry(&admission);
        let owner = support::owner(&admission);
        let before = owner.snapshot(&admission.scope).unwrap();
        let parent_bytes = admission.parent.to_bytes().unwrap();
        let calls = Arc::new(AtomicUsize::new(0));
        let (mut parent_encoder, mut candidate_encoder) = support::encoders(&admission, &calls);
        let host = AgentdSharedDenseReplayHostV1::new(
            Arc::clone(&source.store),
            source.consumer.clone(),
            id("cell"),
        );
        let mut session = host
            .admit(
                source.granted.policy_id(),
                &ledger,
                &data,
                &registry,
                &owner,
                (&mut parent_encoder, &mut candidate_encoder),
                admission.clone(),
                /*now*/ 50,
            )
            .await
            .unwrap();
        let candidate = session
            .propose(&ledger, &owner, &registry, /*now*/ 50)
            .await
            .unwrap()
            .unwrap();
        let replay = session
            .propose(&ledger, &owner, &registry, /*now*/ 50)
            .await
            .unwrap()
            .unwrap();
        assert_eq!(replay.proposal(), candidate.proposal());
        assert_eq!(replay.manifest(), candidate.manifest());
        assert_eq!(replay.artifact(), candidate.artifact());
        assert_eq!(
            calls.load(Ordering::SeqCst) as u64,
            candidate.encoder_forwards()
        );
        assert_eq!(candidate.encoder_forwards(), doc.rows.len() as u64 + 1);
        assert_eq!(candidate.proposal().authority, AuthorityPosture::DENY_ALL);
        assert_eq!(admission.parent.to_bytes().unwrap(), parent_bytes);
        assert_eq!(owner.snapshot(&admission.scope).unwrap(), before);
        let cold =
            CellHeadArtifactV1::from_bytes(&candidate.artifact().to_bytes().unwrap()).unwrap();
        let request = SharedEncoderRequestV1 {
            request_id: id("novel.advisory.input"),
            generation: cold.head().generation(),
            encoder_digest: cold.head().encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&[Q / 2]),
            input_features_q24: vec![Q / 2],
        };
        let batch = candidate_encoder
            .encode_for_cells(&request, &[id("cell")])
            .unwrap();
        let output = cold.head().evaluate(&batch).unwrap();
        assert!(output.action_logits_q24[1] > output.action_logits_q24[0]);
        assert!(output.value_q24 > Q / 2);
        source
            .store
            .revoke_shared_experience(&source.access, &source.granted)
            .await
            .unwrap();
        assert!(
            session
                .propose(&ledger, &owner, &registry, /*now*/ 50)
                .await
                .is_err(),
            "cached candidate must not bypass current permission"
        );
    }
}

#[tokio::test]
async fn native_admission_and_failure_replay_keep_scope_budget_and_retention_closed() {
    enum Attack {
        WrongParameterScope,
        EncoderBudget,
        Retention,
        ParentRevoked,
    }
    for attack in [
        Attack::WrongParameterScope,
        Attack::EncoderBudget,
        Attack::Retention,
        Attack::ParentRevoked,
    ] {
        let mut doc = document();
        let mut admission = support::admission();
        doc.encoder_digest = admission.parent.head().encoder_digest().into_array();
        let purpose = match attack {
            Attack::WrongParameterScope => source_support::purpose(),
            Attack::EncoderBudget | Attack::Retention | Attack::ParentRevoked => dense_purpose(),
        };
        let source = SourceFixture::new(serde_json::to_string(&doc).unwrap(), purpose).await;
        let fixture = Fixture::new();
        let mut ledger = fixture.writer();
        collect(
            &mut ledger,
            &doc,
            source
                .granted
                .source_support_digest()
                .as_str()
                .parse()
                .unwrap(),
            &[0, 1 << 32, 0],
        );
        let data = freeze(&ledger);
        match attack {
            Attack::EncoderBudget => admission.maximum_encoder_forwards = 3,
            Attack::Retention => admission.optimizer.maximum_retention_output_delta_q24 = 0,
            Attack::WrongParameterScope | Attack::ParentRevoked => {}
        }
        let mut registry = support::registry(&admission);
        let owner = support::owner(&admission);
        let calls = Arc::new(AtomicUsize::new(0));
        let (mut parent_encoder, mut candidate_encoder) = support::encoders(&admission, &calls);
        let host = AgentdSharedDenseReplayHostV1::new(
            Arc::clone(&source.store),
            source.consumer.clone(),
            id("cell"),
        );
        let admitted = host
            .admit(
                source.granted.policy_id(),
                &ledger,
                &data,
                &registry,
                &owner,
                (&mut parent_encoder, &mut candidate_encoder),
                admission.clone(),
                /*now*/ 50,
            )
            .await;
        match attack {
            Attack::WrongParameterScope | Attack::EncoderBudget => {
                assert!(admitted.is_err());
                assert_eq!(calls.load(Ordering::SeqCst), 0);
            }
            Attack::Retention => {
                let mut session = admitted.unwrap();
                for _ in 0..2 {
                    assert!(matches!(
                        session
                            .propose(&ledger, &owner, &registry, /*now*/ 50)
                            .await,
                        Err(SharedDenseCellError::Cell(CellExecutionError::InvalidInput))
                    ));
                }
            }
            Attack::ParentRevoked => {
                let mut session = admitted.unwrap();
                registry
                    .append(ArtifactEvent::Revoke(StateChange {
                        event_id: id("withdraw.parent"),
                        artifact_id: admission.parent_artifact_id.clone(),
                        evaluator_id: id("artifact-owner"),
                        reason_digest: digest("parent-review"),
                    }))
                    .unwrap();
                assert!(matches!(
                    session
                        .propose(&ledger, &owner, &registry, /*now*/ 50)
                        .await,
                    Err(SharedDenseCellError::Cell(
                        CellExecutionError::CommitConflict
                    ))
                ));
            }
        }
    }
}
