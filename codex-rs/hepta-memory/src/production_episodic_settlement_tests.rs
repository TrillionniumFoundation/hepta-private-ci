use pretty_assertions::assert_eq;

use super::test_support::Fixture;
use super::test_support::fixture;
use crate::CognitiveRecoveryRequirement;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::cognitive_test_support;
use crate::episodic_test_support::GOLDEN;
use crate::episodic_test_support::SourceWitness;
use crate::episodic_test_support::TestResult;

#[tokio::test]
async fn recovered_episodic_pool_rejects_implicit_commit_after_uncertain_settlement() -> TestResult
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
    writer
        .cognitive_mutation_capability()?
        .import_episodic_snapshot(
            &access,
            &CognitiveScope::AgentPrivate,
            GOLDEN,
            &SourceWitness::current(GOLDEN),
        )
        .await?;
    let cut = writer.recovery_anchor().await?;
    drop(writer);
    store.close().await;
    let layout = cognitive_test_support::layout(&directory, &authority.agent_id);
    let recovered = CognitiveStore::open_with_recovery(
        &layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&cut),
        &authority,
        verifier.as_ref(),
    )
    .await?;

    drop(recovered.commit_gate.transition_attempt());
    let result = sqlx::query("CREATE TABLE refused_recovery_commit (value INTEGER)")
        .execute(&recovered.pool)
        .await;
    assert!(
        result.is_err(),
        "recovered connection must retain the commit interlock"
    );
    if let Err(error) = result {
        assert_eq!(
            error
                .as_database_error()
                .and_then(sqlx::error::DatabaseError::code)
                .as_deref(),
            Some("531")
        );
    }
    let tables: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE name = 'refused_recovery_commit'",
    )
    .fetch_one(&recovered.pool)
    .await?;
    assert_eq!(tables, 0);
    assert_eq!(recovered.recovery_anchor().await?, cut);
    recovered.close().await;
    directory.close()?;
    Ok(())
}
