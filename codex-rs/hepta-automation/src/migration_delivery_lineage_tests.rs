//! Original owner data remains usable through the current delivery API after upgrade.
use pretty_assertions::assert_eq;

use super::*;
use crate::CircuitCommandV2;
use crate::CircuitCommittedTraceV2;
use crate::CircuitEventV2;
use crate::CircuitLearningOutboxErrorV1;
use crate::TaskFlowFence;
use crate::circuit_runtime_tests::completion;
use crate::circuit_runtime_tests::definition;
use crate::circuit_runtime_tests::digest;
use crate::circuit_runtime_tests::start;

type DefinitionRow = (String, String, i64, String, String);
type RunRow = (String, String, String, i64, String, String, String);
type EventRow = (
    String,
    String,
    i64,
    String,
    String,
    String,
    String,
    String,
    String,
);
type DeliveryRow = (String, String, String, Option<String>, Option<String>, i64);

#[tokio::test]
async fn original_pending_claim_and_retired_ack_use_current_owner_after_cold_upgrade()
-> FixtureResult<()> {
    for cut in [23, 24, 25] {
        let source_root = tempfile::tempdir()?;
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let fence = TaskFlowFence::new(
            owner.clone(),
            "circuit-owner",
            /*owner_epoch*/ 1,
            /*spawn_generation*/ 1,
            "fence-1".to_string(),
        )?;
        let source = AutomationStore::open_root(
            source_root.path().canonicalize()?.join("current-owner"),
            owner.clone(),
        )
        .await?;
        let request = digest("retained-current-request");
        let head = digest("retained-current-head");
        let mut intents = Vec::new();
        let mut original = Vec::new();
        let mut traces = Vec::new();
        for (index, id) in ["01-unclaimed", "02-claimed", "03-retired"]
            .into_iter()
            .enumerate()
        {
            let trace: CircuitCommittedTraceV2 = {
                let store = &source;
                let fence = &fence;
                let mut input = start();
                input.run_id = id.into();
                let mut receipt = store
                    .create_bounded_circuit_run(&definition(), &input, fence)
                    .await?;
                let mut event = CircuitEventV2::Advance { quantum: 1 };
                for index in 0..3 {
                    receipt = store
                        .apply_bounded_circuit_command(&CircuitCommandV2 {
                            run_id: id.into(),
                            command_id: format!("step-{index}"),
                            fence: fence.clone(),
                            expected_revision: receipt.run.revision(),
                            now_ms: 11 + index,
                            event,
                        })
                        .await?;
                    event = if index == 0 {
                        CircuitEventV2::Complete {
                            completion: completion(
                                &receipt.dispatches[0],
                                &["done"],
                                "observed-result",
                            ),
                        }
                    } else {
                        CircuitEventV2::Advance { quantum: 1 }
                    };
                }
                store
                    .bounded_circuit_committed_trace(id)
                    .await?
                    .ok_or("completed original trace")?
            };
            let intent = source
                .enqueue_circuit_learning(&trace, digest("original-objective"))
                .await
                .expect("real original delivery");
            if index != 0 {
                assert!(
                    source
                        .claim_circuit_learning(&intent, &request)
                        .await
                        .expect("first claim")
                );
            }
            if index == 2 {
                source
                    .acknowledge_circuit_learning(&intent, &request, &head)
                    .await
                    .expect("real original ACK");
                source
                    .retire_acknowledged_circuit_learning(&intent, &request, &head)
                    .await
                    .expect("retire original delivery slot");
            }
            original.push(
                source
                    .circuit_learning_delivery(id)
                    .await
                    .expect("delivery")
                    .expect("row"),
            );
            intents.push(intent);
            traces.push(trace);
        }

        // Populate the historical SQL schema with actual bytes emitted by the
        // unchanged circuit owner. No fabricated trace, intent, claim or ACK is
        // treated as permission by this migration fixture.
        let definitions: Vec<DefinitionRow> = sqlx::query_as(
            "SELECT owner_agent_id,circuit_id,version,definition_digest,definition_json
             FROM bounded_circuit_v2_definitions ORDER BY owner_agent_id,circuit_id,version",
        )
        .fetch_all(&source.pool)
        .await?;
        let runs: Vec<RunRow> = sqlx::query_as(
            "SELECT owner_agent_id,run_id,definition_digest,revision,state_json,state_digest,last_event_digest
             FROM bounded_circuit_v2_runs ORDER BY owner_agent_id,run_id",
        )
        .fetch_all(&source.pool)
        .await?;
        let events: Vec<EventRow> = sqlx::query_as(
            "SELECT owner_agent_id,run_id,seq,command_id,command_digest,event_json,previous_digest,state_digest,event_digest
             FROM bounded_circuit_v2_events ORDER BY owner_agent_id,run_id,seq",
        )
        .fetch_all(&source.pool)
        .await?;
        let deliveries: Vec<DeliveryRow> = sqlx::query_as(
            "SELECT owner_agent_id,run_id,intent_json,request_digest,acknowledged_head,retired
             FROM circuit_learning_outbox_v1 ORDER BY owner_agent_id,run_id",
        )
        .fetch_all(&source.pool)
        .await?;
        source.close().await;
        drop(source);

        let (historical, _history_root) =
            super::bounded_lineage::original_bounded_pool(cut).await?;
        for row in &definitions {
            sqlx::query("INSERT INTO bounded_circuit_v2_definitions VALUES(?,?,?,?,?)")
                .bind(&row.0)
                .bind(&row.1)
                .bind(row.2)
                .bind(&row.3)
                .bind(&row.4)
                .execute(&historical)
                .await?;
        }
        for row in &runs {
            sqlx::query("INSERT INTO bounded_circuit_v2_runs VALUES(?,?,?,?,?,?,?)")
                .bind(&row.0)
                .bind(&row.1)
                .bind(&row.2)
                .bind(row.3)
                .bind(&row.4)
                .bind(&row.5)
                .bind(&row.6)
                .execute(&historical)
                .await?;
        }
        for row in &events {
            sqlx::query("INSERT INTO bounded_circuit_v2_events VALUES(?,?,?,?,?,?,?,?,?)")
                .bind(&row.0)
                .bind(&row.1)
                .bind(row.2)
                .bind(&row.3)
                .bind(&row.4)
                .bind(&row.5)
                .bind(&row.6)
                .bind(&row.7)
                .bind(&row.8)
                .execute(&historical)
                .await?;
        }
        for row in &deliveries {
            sqlx::query("INSERT INTO bounded_circuit_learning_outbox_v1 VALUES(?,?,?,?,?,?)")
                .bind(&row.0)
                .bind(&row.1)
                .bind(&row.2)
                .bind(&row.3)
                .bind(&row.4)
                .bind(row.5)
                .execute(&historical)
                .await?;
        }
        let destination = tempfile::tempdir()?;
        let root = destination.path().canonicalize()?;
        sqlx::query("VACUUM INTO ?")
            .bind(
                root.join(AUTOMATION_DB_FILENAME)
                    .to_str()
                    .ok_or("historical path")?,
            )
            .execute(&historical)
            .await?;
        historical.close().await;

        let upgraded = AutomationStore::open_root(root.clone(), owner.clone()).await?;
        let transferred: Vec<DeliveryRow> = sqlx::query_as(
            "SELECT owner_agent_id,run_id,intent_json,request_digest,acknowledged_head,retired
             FROM circuit_learning_outbox_v1 ORDER BY owner_agent_id,run_id",
        )
        .fetch_all(&upgraded.pool)
        .await?;
        assert_eq!(
            transferred, deliveries,
            "all six columns retained at cut {cut}"
        );
        for (intent, expected) in intents.iter().zip(&original) {
            assert_eq!(
                upgraded
                    .circuit_learning_delivery(&intent.source_run_id)
                    .await
                    .expect("current delivery"),
                Some(expected.clone())
            );
        }
        let pending = upgraded
            .pending_circuit_learning(64)
            .await
            .expect("current pending");
        assert_eq!(
            pending
                .iter()
                .map(|row| row.intent.clone())
                .collect::<Vec<_>>(),
            vec![intents[0].clone(), intents[1].clone()]
        );
        for intent in &intents[1..] {
            assert!(
                !upgraded
                    .claim_circuit_learning(intent, &request)
                    .await
                    .expect("readback only")
            );
            assert!(matches!(
                upgraded
                    .claim_circuit_learning(intent, &digest("different-request"))
                    .await,
                Err(CircuitLearningOutboxErrorV1::Conflict)
            ));
        }
        assert_eq!(
            upgraded
                .enqueue_circuit_learning(&traces[2], digest("original-objective"))
                .await
                .expect("exact retained enqueue"),
            intents[2]
        );
        upgraded
            .retire_acknowledged_circuit_learning(&intents[2], &request, &head)
            .await
            .expect("same retired ACK");
        assert!(matches!(
            upgraded
                .retire_acknowledged_circuit_learning(&intents[2], &request, &digest("other-head"))
                .await,
            Err(CircuitLearningOutboxErrorV1::Conflict)
        ));
        assert!(
            upgraded
                .claim_circuit_learning(&intents[0], &request)
                .await
                .expect("first current claim")
        );
        assert!(
            !upgraded
                .claim_circuit_learning(&intents[0], &request)
                .await
                .expect("no repeated claim")
        );
        upgraded.close().await;

        let reopened = AutomationStore::open_root(root, owner).await?;
        assert!(
            !reopened
                .claim_circuit_learning(&intents[0], &request)
                .await
                .expect("cold readback only")
        );
        assert_eq!(
            reopened
                .circuit_learning_delivery(&intents[2].source_run_id)
                .await
                .expect("retired readback"),
            Some(original[2].clone())
        );
        assert_eq!(
            reopened
                .pending_circuit_learning(64)
                .await
                .expect("pending after reopen")
                .len(),
            2
        );
        reopened.close().await;
    }
    Ok(())
}
