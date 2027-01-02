//! Exercise selector retention through the real unique writer and sealed port.

use super::*;
use crate::control_actor_signed_fixture as fixture;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use pretty_assertions::assert_eq;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn selector() -> NativeRetrievalAssignmentSelectorV1 {
    let owner = fixture::request("selector");
    let publication = Digest32::of_bytes(b"actor retrieval publication");
    let original_request_id = 7_u64;
    let mut identity = b"hepta.agentd.retrieval-assignment.v2".to_vec();
    identity.extend_from_slice(&(owner.principal_id.len() as u64).to_be_bytes());
    identity.extend_from_slice(owner.principal_id.as_bytes());
    identity.extend_from_slice(&owner.worker_generation.to_be_bytes());
    identity.extend_from_slice(&original_request_id.to_be_bytes());
    identity.extend_from_slice(publication.as_array());
    NativeRetrievalAssignmentSelectorV1 {
        schema_version: 1,
        owner_agent_id: owner.principal_id,
        owner_generation: owner.worker_generation,
        publication_id: publication.to_string(),
        original_request_id,
        ledger_binding_digest: "3".repeat(64),
        record_id: format!("retrieval-assignment-v2:{}", Digest32::of_bytes(&identity)),
        episode_id: format!("retrieval-episode-v2:{original_request_id}:{publication}"),
        sequence: 1,
        event_digest: "4".repeat(64),
        predecessor_chain_digest: "0".repeat(64),
        chain_digest: "5".repeat(64),
        context_exposed: true,
        published_context_digest: Some("2".repeat(64)),
    }
}

async fn prepare(
    writer: &mut NativeJournalWriterHandle,
    request_id: &str,
) -> TestResult<(NativeRunRecord, NativePreEffectAbortToken)> {
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)?
        .as_millis()
        .try_into()?;
    let plan = fixture::plan(request_id, now);
    writer
        .reserve_native(fixture::request(request_id), /*maximum_in_flight*/ 1)
        .await?;
    writer.bind_native_execution(request_id, &plan, now).await?;
    let mut dispatch = fixture::dispatch("retrieval-thread");
    dispatch.owner_context_digest = Some("2".repeat(64));
    Ok(writer
        .dispatch_native_authorized_with_pre_effect_abort(request_id, dispatch, &plan, now)
        .await?)
}

fn pause(writer: &NativeJournalWriterHandle) -> TestResult<std::sync::mpsc::SyncSender<()>> {
    let (entered, entry) = std::sync::mpsc::sync_channel(1);
    let (release, blocked) = std::sync::mpsc::sync_channel(1);
    writer.send(Command::TestPause {
        entered,
        release: blocked,
    })?;
    entry.recv_timeout(Duration::from_secs(5))?;
    Ok(release)
}

#[tokio::test]
async fn retained_selector_returns_the_same_live_abort_capability() -> TestResult {
    let paths = tempfile::tempdir()?;
    let journal = paths.path().join("control.journal");
    let actor = NativeJournalWriterActor::spawn(journal.clone(), /*capacity*/ 8)?;
    let mut writer = actor.handle();
    let (prepared, token) = prepare(&mut writer, "retained").await?;
    let (token, binding) = writer
        .retain_native_retrieval_selector(token, selector())
        .await?;
    let binding = binding?;
    assert_eq!(writer.record("retained".to_string()).await?, Some(prepared));
    let before_repeat = std::fs::read(&journal)?;
    let (token, repeated) = writer
        .retain_native_retrieval_selector(token, selector())
        .await?;
    assert_eq!(repeated?, binding);
    assert_eq!(std::fs::read(&journal)?, before_repeat);
    let stopped = writer
        .abort_native_before_effect(token, "cancelled before model dispatch".to_string())
        .await?;
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert_eq!(stopped.turn_id, None);
    assert_eq!(stopped.observation, None);
    assert_eq!(
        stopped.pre_dispatch_stop.as_deref(),
        Some("cancelled before model dispatch")
    );
    actor.shutdown().await?;
    let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    assert_eq!(reopened.native_record("retained"), Some(&stopped));
    assert_eq!(
        reopened.native_retrieval_selector_binding_digest("retained")?,
        binding
    );
    Ok(())
}

#[tokio::test]
async fn another_owner_rejects_retention_and_returns_the_original_token() -> TestResult {
    let paths = tempfile::tempdir()?;
    let first = NativeJournalWriterActor::spawn(paths.path().join("first"), /*capacity*/ 8)?;
    let second_path = paths.path().join("second");
    let second = NativeJournalWriterActor::spawn(second_path.clone(), /*capacity*/ 8)?;
    let mut original = first.handle();
    let mut unrelated = second.handle();
    let (prepared, token) = prepare(&mut original, "owned").await?;
    let before = std::fs::read(&second_path)?;
    let (token, rejected) = unrelated
        .retain_native_retrieval_selector(token, selector())
        .await?;
    assert!(rejected.is_err());
    assert_eq!(std::fs::read(&second_path)?, before);
    assert_eq!(original.record("owned".to_string()).await?, Some(prepared));
    let (token, retained) = original
        .retain_native_retrieval_selector(token, selector())
        .await?;
    retained?;
    let stopped = original
        .abort_native_before_effect(token, "no model effect".to_string())
        .await?;
    assert_eq!(stopped.state, NativeReservationState::Released);
    first.shutdown().await?;
    second.shutdown().await?;
    Ok(())
}

#[tokio::test]
async fn cancellation_before_retention_preserves_the_owner_cut_and_journal() -> TestResult {
    let paths = tempfile::tempdir()?;
    let journal = paths.path().join("control.journal");
    let actor = NativeJournalWriterActor::spawn(journal.clone(), /*capacity*/ 8)?;
    let mut writer = actor.handle();
    let (_, token) = prepare(&mut writer, "cancelled").await?;
    let cancelled = writer.cancel_native("cancelled").await?;
    let bytes = std::fs::read(&journal)?;
    let (token, rejected) = writer
        .retain_native_retrieval_selector(token, selector())
        .await?;
    assert!(rejected.is_err());
    assert_eq!(std::fs::read(&journal)?, bytes);
    assert_eq!(
        writer.record("cancelled".to_string()).await?,
        Some(cancelled.clone())
    );
    drop(token);
    actor.shutdown().await?;
    let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    assert_eq!(reopened.native_record("cancelled"), Some(&cancelled));
    assert!(
        reopened
            .native_retrieval_selector_binding_digest("cancelled")
            .is_err()
    );
    Ok(())
}

#[tokio::test]
async fn expired_retention_reply_neither_aborts_nor_starts_the_prepared_effect() -> TestResult {
    let paths = tempfile::tempdir()?;
    let journal = paths.path().join("control.journal");
    let actor = NativeJournalWriterActor::spawn(journal.clone(), /*capacity*/ 8)?;
    let mut writer = actor.handle();
    let (prepared, token) = prepare(&mut writer, "unknown").await?;
    let release = pause(&writer)?;
    let mut waiting = writer.clone();
    waiting.reply_timeout = Duration::from_millis(20);
    let result = waiting
        .retain_native_retrieval_selector(token, selector())
        .await;
    assert!(matches!(
        result,
        Err(NativeControlPortError::Actor(
            NativeControlActorError::AcceptedDeadlineExceeded
        ))
    ));
    // The accepted command still owns the non-cloneable token. The caller has
    // neither an abort proof nor permission to continue to the model effect.
    release.send(())?;
    assert_eq!(
        writer.record("unknown".to_string()).await?,
        Some(prepared.clone())
    );
    assert_eq!(writer.queue_metrics()?.successful_replies_lost, 1);
    actor.shutdown().await?;
    let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    assert_eq!(reopened.native_record("unknown"), Some(&prepared));
    assert_eq!(prepared.state, NativeReservationState::Dispatching);
    assert_eq!(prepared.turn_id, None);
    assert_eq!(prepared.observation, None);
    assert_eq!(prepared.pre_dispatch_stop, None);
    reopened.native_retrieval_selector_binding_digest("unknown")?;
    Ok(())
}

#[tokio::test]
async fn full_retention_queue_rejects_without_a_success_or_new_effect() -> TestResult {
    let paths = tempfile::tempdir()?;
    let journal = paths.path().join("control.journal");
    let limits = NativeWriterLimits {
        ordinary_queue_capacity: 1,
        ..Default::default()
    };
    let actor =
        NativeJournalWriterActor::spawn_with_limits(journal.clone(), /*capacity*/ 8, limits)?;
    let mut writer = actor.handle();
    let (prepared, token) = prepare(&mut writer, "full").await?;
    let bytes = std::fs::read(&journal)?;
    let release = pause(&writer)?;
    let (reply, response) = oneshot::channel();
    writer.send(Command::Record {
        request_id: "full".to_string(),
        reply,
    })?;
    let rejected = writer
        .retain_native_retrieval_selector(token, selector())
        .await;
    assert!(matches!(
        rejected,
        Err(NativeControlPortError::Actor(
            NativeControlActorError::Overloaded
        ))
    ));
    release.send(())?;
    assert_eq!(response.await?, Some(prepared.clone()));
    assert_eq!(std::fs::read(&journal)?, bytes);
    actor.shutdown().await?;
    let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    assert_eq!(reopened.native_record("full"), Some(&prepared));
    assert!(
        reopened
            .native_retrieval_selector_binding_digest("full")
            .is_err()
    );
    Ok(())
}
