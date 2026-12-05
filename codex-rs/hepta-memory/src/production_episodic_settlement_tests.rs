use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

use super::test_support::Fixture;
use super::test_support::fixture;
use crate::CognitiveRecoveryRequirement;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::EpisodicSnapshotAdmission;
use crate::EpisodicSnapshotVerifier;
use crate::ProductionWriterError;
use crate::cognitive_test_support;
use crate::episodic_test_support::GOLDEN;
use crate::episodic_test_support::SourceWitness;
use crate::episodic_test_support::TestResult;

struct PanicAtFinalSourceCheck(SourceWitness);

impl EpisodicSnapshotVerifier for PanicAtFinalSourceCheck {
    fn verify_current(&self, snapshot_json: &str) -> Result<EpisodicSnapshotAdmission, String> {
        if self.0.checks.load(Ordering::SeqCst) == 1 {
            panic!("episodic final source recheck fault");
        }
        self.0.verify_current(snapshot_json)
    }
}

#[tokio::test]
async fn panic_after_native_writes_fences_connections_and_enforces_recovery_backend() -> TestResult
{
    let Fixture {
        directory,
        store,
        writer,
        authority,
        verifier,
        access,
        ..
    } = fixture().await?;
    let original_cut = writer.recovery_anchor().await?;
    let mut other_connection = store.pool.acquire().await?;
    let capability = writer.cognitive_mutation_capability()?;
    let source = PanicAtFinalSourceCheck(SourceWitness::current(GOLDEN));
    let pending = tokio::spawn(async move {
        capability
            .import_episodic_snapshot(&access, &CognitiveScope::AgentPrivate, GOLDEN, &source)
            .await
    });
    let failure = pending.await.expect_err("final source recheck must panic");
    assert!(failure.is_panic());
    let panic = failure.into_panic();
    assert_eq!(
        panic.downcast_ref::<&str>().copied(),
        Some("episodic final source recheck fault")
    );

    assert!(matches!(
        writer.verify_current_authority().await,
        Err(ProductionWriterError::CheckpointFenced)
    ));
    // This connection was already open before the uncertain import. A caller
    // outside the semantic writer must still hit the actual SQLite commit hook.
    assert!(
        sqlx::query("CREATE TABLE episodic_unsettled_probe (value INTEGER)")
            .execute(&mut *other_connection)
            .await
            .is_err()
    );
    let persisted_probe: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE name = 'episodic_unsettled_probe'",
    )
    .fetch_one(&mut *other_connection)
    .await?;
    assert_eq!(persisted_probe, 0);
    drop(other_connection);
    store.close().await;
    drop(writer);

    let layout = cognitive_test_support::layout(&directory, &authority.agent_id);
    #[cfg(not(unix))]
    let before = super::test_support::recovery_source_image(layout.cognitive_root())?;
    let recovery = CognitiveStore::open_with_recovery(
        &layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&original_cut),
        &authority,
        verifier.as_ref(),
    )
    .await;
    #[cfg(unix)]
    {
        let recovered = recovery?;
        assert_eq!(recovered.recovery_anchor().await?, original_cut);
    }
    #[cfg(not(unix))]
    {
        // Keep the uncertain import fenced when no retained-descriptor backend
        // exists; refusal cannot rewrite or publish a recovered generation.
        assert!(matches!(
            recovery,
            Err(crate::CognitiveRecoveryError::Indeterminate(message))
                if message == codex_state::SqliteRecoveryError::Indeterminate.to_string()
        ));
        assert_eq!(
            super::test_support::recovery_source_image(layout.cognitive_root())?,
            before
        );
    }
    Ok(())
}
