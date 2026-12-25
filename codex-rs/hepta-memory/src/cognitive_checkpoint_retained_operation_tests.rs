use super::*;
use crate::LocalOutcomeState;
use crate::notes_operation_intent;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn retained_operation_reads_exact_original_bytes_without_a_new_event_or_dispatch_right()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let writer = &fixture.writer;
    assert!(writer.retained_operation("absent").await?.is_none());
    let wire: serde_json::Value =
        serde_json::from_str(include_str!("../tests/fixtures/notes-target-v1.json"))?;
    let payload = wire["request_utf8"]
        .as_str()
        .ok_or("missing Notes fixture request")?
        .to_string();
    let request: serde_json::Value = serde_json::from_str(&payload)?;
    let target: crate::NotesTargetIdentity = serde_json::from_value(request["target"].clone())?;
    let owner = writer.owner_agent_id();
    let operation = notes_operation_intent(
        &target,
        &payload,
        StableId::new(owner.as_str())?,
        Generation::new(1)?,
    )?;
    let queued = writer
        .prepare_operation(
            operation.clone(),
            crate::NOTES_REPLACE_TOPIC_V1,
            payload.clone(),
        )
        .await?;
    let before = writer.recovery_anchor().await?;
    let retained = writer
        .retained_operation(operation.operation_id().as_str())
        .await?
        .ok_or("missing original operation")?;
    assert_eq!(
        (
            retained.operation,
            retained.payload_json,
            retained.topic,
            retained.state
        ),
        (
            operation.clone(),
            payload.clone(),
            crate::NOTES_REPLACE_TOPIC_V1.to_string(),
            LocalOutcomeState::Queued
        )
    );
    assert_eq!(writer.recovery_anchor().await?, before);
    writer
        .mark_indeterminate(queued.occurrence_key, "fixture effect outcome unknown")
        .await?;
    let before = writer.recovery_anchor().await?;
    assert_eq!(
        writer
            .retained_operation(operation.operation_id().as_str())
            .await?
            .ok_or("missing original operation")?
            .state,
        LocalOutcomeState::Indeterminate
    );
    assert_eq!(writer.recovery_anchor().await?, before);
    let transaction = fixture.store.pool.begin_with("BEGIN IMMEDIATE").await?;
    drop(fixture.store.commit_gate.checkpoint_attempt());
    transaction.rollback().await?;
    assert!(writer.checkpoint_fenced());
    let retained = writer
        .retained_operation(operation.operation_id().as_str())
        .await?
        .ok_or("fenced generation lost its read-only operation")?;
    assert_eq!(
        (retained.operation, retained.payload_json, retained.state),
        (
            operation.clone(),
            payload.clone(),
            LocalOutcomeState::Indeterminate
        )
    );
    assert_eq!(writer.recovery_anchor().await?, before);
    assert!(
        writer
            .prepare_operation(operation, crate::NOTES_REPLACE_TOPIC_V1, payload)
            .await
            .is_err()
    );
    Ok(())
}
