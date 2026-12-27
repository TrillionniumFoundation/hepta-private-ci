//! Runtime binding and supervision use the real recovered writer and SQLite
//! owner. The Unix-only case starts the actual embedded Agentd/App Server path.

use std::sync::Arc;
#[cfg(unix)]
use std::sync::atomic::Ordering;
use std::time::Duration;

use anyhow::Context;
use anyhow::Result;
use codex_arg0::Arg0DispatchPaths;
use codex_hepta_contracts::AuthorityClock;
#[cfg(unix)]
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_memory::LocalOutcomeState;
use pretty_assertions::assert_eq;
use tokio_util::sync::CancellationToken;

use super::compaction_recovery_test_support::RuntimeFixture;
use crate::AgentdCompactionRecoveryRuntimeConfigV1;
use crate::AgentdError;
#[cfg(feature = "qualification-cognitive-write")]
use crate::AgentdProductionWriterHost;
use crate::AgentdState;
use crate::RuntimeTasks;

const WRONG_WRITER: &str = "compaction recovery is not bound to the runtime's exact writer owner";

fn recovery(fixture: &RuntimeFixture) -> Result<AgentdCompactionRecoveryRuntimeConfigV1> {
    let clock: Arc<dyn AuthorityClock> = fixture.clock.clone();
    Ok(AgentdCompactionRecoveryRuntimeConfigV1::new(
        Arc::clone(&fixture.compaction),
        clock,
        Duration::from_millis(50),
    )?)
}

#[tokio::test]
async fn compaction_runtime_preserves_distinct_authenticated_process_and_writer_generations()
-> Result<()> {
    use super::compaction_recovery_test_support::REVOKED;
    use super::compaction_recovery_test_support::verifier;

    let mut fixture = RuntimeFixture::with_lease_generation(/*lease_generation*/ 7).await?;
    let bound = fixture.writer.writer();
    assert_eq!(
        (
            fixture.writer.spawn_generation(),
            bound.generation(),
            fixture.fleet.config()?.identity().spawn_generation,
        ),
        (1, 7, 1),
    );
    // Possessing the durable writer alone still cannot authorize this split.
    assert!(
        verifier(Arc::clone(&fixture.live))
            .verify_sender_process_binding(
                bound.authority(),
                bound.owner_agent_id(),
                bound.lease_id(),
                bound.generation(),
                fixture.fleet.config()?.identity().spawn_generation,
            )
            .is_err()
    );
    let mut config = fixture
        .fleet
        .take_config()?
        .with_compaction_recovery_runtime(recovery(&fixture)?)?;
    let mut wrong_process = config.identity().clone();
    wrong_process.spawn_generation = bound.generation();
    assert!(matches!(
        fixture
            .compaction
            .require_runtime_writer(&wrong_process, fixture.writer.as_ref()),
        Err(AgentdError::GenerationFenced(reason)) if reason == WRONG_WRITER,
    ));
    let runtime = config
        .take_compaction_recovery_runtime()
        .context("configured registered owner")?;
    runtime.require_configuration(&config)?;
    let owner = runtime.attach(config.identity(), Arc::clone(&fixture.writer))?;
    let before = bound.recovery_anchor().await?;
    let (identity, registry, _writer_lock) = config.into_parts();
    let state = AgentdState::new(identity, registry, /*event_capacity*/ 128)?;
    owner.reconcile_once(&state).await?;
    assert_eq!(bound.recovery_anchor().await?, before);
    fixture
        .live
        .store(false, std::sync::atomic::Ordering::SeqCst);
    assert!(matches!(
        owner.reconcile_once(&state).await,
        Err(AgentdError::ProductionWriter(
            codex_hepta_cognitive_store::ProductionWriterError::AuthorityRejected(reason),
        )) if reason == REVOKED,
    ));
    assert_eq!(bound.recovery_anchor().await?, before);
    Ok(())
}

#[tokio::test]
async fn compaction_runtime_rejects_independent_writer_with_the_same_text_identity() -> Result<()> {
    let bound = RuntimeFixture::new().await?;
    let mut replacement = RuntimeFixture::new().await?;
    assert_eq!(
        bound.writer.writer().owner_agent_id(),
        replacement.writer.writer().owner_agent_id()
    );
    assert_eq!(
        bound.writer.writer().generation(),
        replacement.writer.writer().generation()
    );
    assert!(!Arc::ptr_eq(
        &bound.writer.writer(),
        &replacement.writer.writer()
    ));
    let result = replacement
        .fleet
        .take_config()?
        .with_compaction_recovery_runtime(recovery(&bound)?);
    assert!(matches!(result, Err(AgentdError::GenerationFenced(reason)) if reason == WRONG_WRITER));
    Ok(())
}

#[tokio::test]
async fn compaction_runtime_rechecks_writer_changed_after_successful_configuration() -> Result<()> {
    let mut bound = RuntimeFixture::new().await?;
    let replacement = RuntimeFixture::new().await?;
    let recovery = recovery(&bound)?;
    let mut config = bound
        .fleet
        .take_config()?
        .with_compaction_recovery_runtime(recovery)?;
    let control_socket = config.identity().control_socket.clone();
    // Private config-child fixture: model a later composition change without
    // adding a public mutation seam or bypassing startup's independent check.
    config.production_writer_host = Some(Arc::clone(&replacement.writer));
    let result = crate::run(config, Arg0DispatchPaths::default()).await;
    assert!(matches!(result, Err(AgentdError::GenerationFenced(reason)) if reason == WRONG_WRITER));
    assert!(
        !control_socket.exists(),
        "rejection precedes runtime readiness/control binding"
    );
    Ok(())
}

#[tokio::test]
async fn compaction_runtime_shutdown_retains_the_same_file_owner_without_settling_queued_work()
-> Result<()> {
    let mut fixture = RuntimeFixture::new().await?;
    let queued = fixture
        .writer
        .writer()
        .admit(
            "runtime:shutdown:queued",
            "runtime.fixture",
            r#"{"metadata_only":true}"#,
        )
        .await?;
    assert!(!queued.external_effect);
    assert_eq!(
        fixture
            .writer
            .writer()
            .status(&queued.occurrence_key)
            .await?,
        LocalOutcomeState::Queued
    );
    let before = fixture.writer.writer().recovery_anchor().await?;

    let mut config = fixture
        .fleet
        .take_config()?
        .with_compaction_recovery_runtime(recovery(&fixture)?)?;
    // Dispatch attachment may clone the outer host while retaining the same
    // underlying writer. That supported composition must remain admissible.
    let same_writer = Arc::new(fixture.writer.as_ref().clone());
    assert!(!Arc::ptr_eq(&same_writer, &fixture.writer));
    assert!(Arc::ptr_eq(&same_writer.writer(), &fixture.writer.writer()));
    config.production_writer_host = Some(Arc::clone(&same_writer));
    let runtime = config
        .take_compaction_recovery_runtime()
        .context("configured owner")?;
    runtime.require_configuration(&config)?;
    let owner = runtime.attach(config.identity(), same_writer)?;
    let (identity, registry, writer_lock) = config.into_parts();
    let state = Arc::new(AgentdState::new(
        identity, registry, /*event_capacity*/ 128,
    )?);
    owner.reconcile_once(state.as_ref()).await?;
    let cancellation = CancellationToken::new();
    // into_parts already returns the exact Arc<File> held by the runtime.
    let weak_lock = Arc::downgrade(&writer_lock);
    // Both fixture hosts share the recovered verifier's original File.
    // Exclude only this local reference, which is transferred to the task.
    let fixture_file_owners = Arc::strong_count(&writer_lock) - 1;
    let mut tasks = RuntimeTasks::new(cancellation.clone(), Duration::from_secs(3))?;
    tasks.spawn_required(
        "compaction-metadata-recovery",
        owner.run(state, cancellation, Arc::clone(&writer_lock)),
    )?;
    drop(writer_lock);
    assert!(
        weak_lock.upgrade().is_some(),
        "the scheduled task retains the exact file Arc"
    );
    assert_eq!(weak_lock.strong_count(), fixture_file_owners + 1);
    tasks.run_until(async { Ok(()) }).await?;
    assert_eq!(tasks.active_count(), 0);
    assert_eq!(weak_lock.strong_count(), fixture_file_owners);
    assert_eq!(
        fixture
            .writer
            .writer()
            .status(&queued.occurrence_key)
            .await?,
        LocalOutcomeState::Queued
    );
    assert_eq!(fixture.writer.writer().recovery_anchor().await?, before);
    // The queued-state and exact-cut checks still use the original writer.
    // Retire both fixture handles before requiring the final File reference
    // to disappear. A leaked runtime owner still fails this original check.
    drop(fixture.compaction);
    drop(fixture.writer);
    assert!(
        weak_lock.upgrade().is_none(),
        "joined shutdown releases its file owner"
    );
    Ok(())
}

#[cfg(unix)]
struct RunningRuntime(tokio::task::JoinHandle<Result<(), AgentdError>>);
#[cfg(unix)]
impl Drop for RunningRuntime {
    fn drop(&mut self) {
        self.0.abort();
    }
}

#[cfg(unix)]
#[tokio::test]
async fn actual_agentd_runtime_advances_durable_pages_and_propagates_required_owner_failure()
-> Result<()> {
    use codex_hepta_cognitive_store::ProductionWriterError;
    use tokio::time::sleep;
    use tokio::time::timeout;

    use super::compaction_recovery_test_support::OWNER;
    use super::compaction_recovery_test_support::REVOKED;

    let mut fixture = RuntimeFixture::new().await?;
    fixture.seed_legacy_reserved_metadata(/*count*/ 513).await?;
    fixture
        .compaction
        .reconcile_startup_with_clock(fixture.clock.as_ref())
        .await?;
    assert_eq!(fixture.cursor().await?, Some((1, 256, 513)));
    let queued = fixture
        .writer
        .writer()
        .admit(
            "runtime:scheduled:queued",
            "runtime.fixture",
            r#"{"metadata_only":true}"#,
        )
        .await?;
    assert!(!queued.external_effect);
    assert_eq!(
        fixture
            .writer
            .writer()
            .status(&queued.occurrence_key)
            .await?,
        LocalOutcomeState::Queued
    );
    let retained_cut = fixture.writer.writer().recovery_anchor().await?;
    let config = fixture
        .fleet
        .take_config()?
        .with_compaction_recovery_runtime(recovery(&fixture)?)?;
    let identity = config.identity().clone();
    // This in-process fixture owns the Supervisor-side lifecycle registry.
    // Agentd observes it but must never promote its own Starting generation.
    let lifecycle_registry = config.registry.clone();
    let lock_path = identity.layout.writer_lock().to_path_buf();
    let client = crate::AgentdClient::new(
        identity.control_socket.clone(),
        identity.agent_id.clone(),
        identity.spawn_generation,
    )?;
    let cli = codex_utils_cargo_bin::cargo_bin("codex")?;
    let mut running = RunningRuntime(tokio::spawn(crate::run(
        config,
        Arg0DispatchPaths {
            codex_self_exe: Some(cli),
            ..Arg0DispatchPaths::default()
        },
    )));
    {
        let observe = async {
            loop {
                // Startup can inspect only the next 256 rows (through sequence512).
                // Sequence513 therefore proves the supervised periodic owner ran.
                if let Some((round, last, high)) = fixture.cursor().await?
                    && high == 513
                    && (round > 1 || (round == 1 && last == 513))
                    && let Ok(health) = client.health().await
                {
                    if health.ready {
                        break;
                    }
                    // Follow the real owner protocol: only a fully initialized
                    // Starting process may be promoted, and the next observation
                    // must still satisfy the original serving-ready predicate.
                    if health.promotion_ready {
                        assert_eq!(health.lifecycle, AgentLifecycle::Starting);
                        let promoted = lifecycle_registry.compare_and_transition(
                            &identity.agent_id,
                            identity.spawn_generation,
                            AgentLifecycle::Running,
                        )?;
                        assert_eq!(promoted.lifecycle, AgentLifecycle::Running);
                        assert_eq!(promoted.generation, identity.spawn_generation + 1);
                    }
                }
                sleep(Duration::from_millis(10)).await;
            }
            Result::<()>::Ok(())
        };
        tokio::pin!(observe);
        timeout(Duration::from_secs(20), async {
            tokio::select! {
                result = &mut running.0 => anyhow::bail!("runtime ended before durable progress/readiness: {result:?}"),
                observed = &mut observe => observed,
            }
        }).await.context("waiting for durable periodic recovery and runtime readiness")??;
    }
    let unchanged: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM compaction_publication_admissions_v2
         WHERE owner_id = ? AND state = 'reserved'
           AND publication_digest IS NULL AND committed_at_unix_seconds IS NULL",
    )
    .bind(OWNER)
    .fetch_one(&fixture.pool)
    .await?;
    assert_eq!(unchanged, 513);

    fixture.live.store(false, Ordering::SeqCst);
    let result = timeout(Duration::from_secs(20), &mut running.0)
        .await
        .context("waiting for required recovery failure after live writer revocation")??;
    assert!(matches!(
        result,
        Err(AgentdError::ProductionWriter(ProductionWriterError::AuthorityRejected(reason)))
            if reason == REVOKED
    ));
    // This read-only exact cut remains available after revocation. It proves
    // the previously queued local intent was not delivered/settled by shutdown;
    // it is not a receipt for an unconfigured external compaction destination.
    assert_eq!(
        fixture.writer.writer().recovery_anchor().await?,
        retained_cut
    );
    let released = std::fs::OpenOptions::new()
        .read(true)
        .write(true)
        .open(lock_path)?;
    // Runtime completion does not retire the fixture's original writer custody.
    assert!(matches!(
        released.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    drop(fixture.compaction);
    drop(fixture.writer);
    released.try_lock()?;
    assert!(running.0.is_finished());
    Ok(())
}

#[cfg(feature = "qualification-cognitive-write")]
#[tokio::test]
async fn compaction_runtime_cannot_construct_an_owner_from_a_qualification_writer() -> Result<()> {
    use std::sync::atomic::AtomicBool;

    use codex_hepta_cognitive_store::DurableCognitiveStore;
    use codex_hepta_cognitive_store::ProductionWriterError;

    use super::compaction_recovery_test_support::FleetFixture;
    use super::compaction_recovery_test_support::authority;
    use super::compaction_recovery_test_support::fixture_manifest;
    use super::compaction_recovery_test_support::now_seconds;
    use super::compaction_recovery_test_support::verifier;
    use crate::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1;

    let fixture = FleetFixture::new()?;
    let config = fixture.config()?;
    let now = now_seconds()?;
    let store = DurableCognitiveStore::open(&config.identity().layout).await?;
    let authority = authority(config.identity().agent_id.clone(), now)?;
    let verifier = verifier(Arc::new(AtomicBool::new(true)));
    let writer = Arc::new(
        AgentdProductionWriterHost::open_with_store(
            store,
            authority,
            verifier.as_ref(),
            "qualification-only-runtime-owner",
            /*lease_generation*/ 1,
        )
        .await?,
    );
    assert!(writer.production_mutation().is_none());
    let database = fixture.directory.path().join("qualification-compact.db");
    let url = format!("sqlite://{}", database.display());
    let (root, manifest) = fixture_manifest(now)?;
    let result = AgentdCompactionCheckpointHostV1::open(
        writer,
        &url,
        root,
        &[manifest],
        "qualification-only-compact-owner",
        /*lease_epoch*/ 1,
        now + 120,
        now,
    )
    .await;
    assert!(matches!(
        result,
        Err(AgentdError::ProductionWriter(
            ProductionWriterError::LiveVerifierRequired
        ))
    ));
    assert!(
        !database.exists(),
        "qualification rejection precedes compact owner construction"
    );
    Ok(())
}
