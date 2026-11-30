use codex_hepta_matrix_store::MatrixRecoveryDisposition;
use codex_hepta_matrix_store::MatrixRecoveryPurpose;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::FakeRuntimeBridge;
use super::MatrixDispatchOutcome;
use super::MatrixRuntime;
use super::MatrixRuntimeRecovery;
use super::agent_id;
use super::event_id;
use super::layout;
use super::open_bound_store;
use super::text_inbox;

#[tokio::test]
async fn scheduled_recovery_does_not_consume_before_its_durable_due_time() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let layout = layout(&temp, &agent_id());
    let store = open_bound_store(&layout).await?;
    let fake = FakeRuntimeBridge::new(agent_id());
    let id = event_id("$recovery-clock");
    store
        .ingest_inbox(&text_inbox(
            id.clone(),
            br#"{"msgtype":"m.text","body":"recover when due"}"#,
        ))
        .await?;
    let attempt = store
        .begin_inbox_recovery(&id, MatrixRecoveryPurpose::Scheduled, /*now_ms*/ 50)
        .await?
        .ok_or_else(|| anyhow::anyhow!("pending event must acquire a recovery attempt"))?;
    store
        .finish_inbox_recovery(
            &id,
            attempt,
            MatrixRecoveryDisposition::Ready,
            /*next_attempt_at_ms*/ 50,
        )
        .await?;
    let runtime = MatrixRuntime::new(store, fake.clone());

    let before_due = runtime.recover_pending(/*limit*/ 1, /*now_ms*/ 49).await?;
    assert_eq!(before_due, MatrixRuntimeRecovery::default());
    assert_eq!(fake.admissions(), 0);
    assert_eq!(fake.unbound_resolutions(), 0);

    let at_due = runtime.recover_pending(/*limit*/ 1, /*now_ms*/ 50).await?;
    assert!(
        matches!(at_due.outcomes.as_slice(), [MatrixDispatchOutcome::Queued { dispatch }] if dispatch.event_id == id)
    );
    assert_eq!(fake.admissions(), 1);
    assert_eq!(fake.unbound_resolutions(), 1);
    runtime.store().close().await;
    Ok(())
}
