use crate::AuthBusAuthorityError as CurrentError;
use crate::AuthBusAuthorityStore as CurrentStore;
use crate::source16d_v1::AuthBusAuthorityError as SourceError;
use crate::source16d_v1::AuthBusAuthorityStore as SourceStore;

use pretty_assertions::assert_eq;
use sqlx::SqlitePool;

type TestResult = Result<(), Box<dyn std::error::Error + Send + Sync>>;
type MigrationRow = (i64, String, String, bool, Vec<u8>, i64);
type IssuerRow = (String, String, Vec<u8>, Vec<u8>, String, Vec<u8>);

async fn migration_rows(pool: &SqlitePool) -> Result<Vec<MigrationRow>, sqlx::Error> {
    sqlx::query_as(
        "SELECT version, description, CAST(installed_on AS TEXT), success, checksum, execution_time
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await
}

async fn retained_issuer(pool: &SqlitePool) -> Result<IssuerRow, sqlx::Error> {
    sqlx::query_as(
        "SELECT issuer_id, purpose, key_epoch, public_key, state, revision
         FROM authbus_issuer_registry WHERE issuer_id = 'issuer:profile-history'",
    )
    .fetch_one(pool)
    .await
}

async fn insert_retained_issuer(pool: &SqlitePool) -> Result<IssuerRow, sqlx::Error> {
    let signing_key = ed25519_dalek::SigningKey::from_bytes(&[93; 32]);
    sqlx::query(
        "INSERT INTO authbus_issuer_registry
         (issuer_id, purpose, key_epoch, auth_version, public_key, state, revision)
         VALUES ('issuer:profile-history', 'message', ?, 1, ?, 'revoked', ?)",
    )
    .bind(1_u64.to_be_bytes().as_slice())
    .bind(signing_key.verifying_key().to_bytes().as_slice())
    .bind(7_u64.to_be_bytes().as_slice())
    .execute(pool)
    .await?;
    retained_issuer(pool).await
}

#[tokio::test]
async fn current_rejects_source_history_without_rewriting_ledger_or_retained_issuer() -> TestResult
{
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("source-history.sqlite");
    let source = SourceStore::open(&path).await?;
    let issuer = insert_retained_issuer(&source.pool).await?;
    let before = migration_rows(&source.pool).await?;
    assert_eq!(
        before.iter().map(|row| row.0).collect::<Vec<_>>(),
        [1, 2, 3, 4, 5, 6, 7, 8]
    );
    source.pool.close().await;

    match CurrentStore::open(&path).await {
        Err(CurrentError::Storage(message)) => {
            assert_eq!(
                message,
                sqlx::migrate::MigrateError::VersionMismatch(5).to_string()
            );
        }
        Err(error) => panic!("unexpected Current history rejection: {error}"),
        Ok(_) => panic!("Current accepted the Source16d migration history"),
    }

    let recovered = SourceStore::open(&path).await?;
    assert_eq!(migration_rows(&recovered.pool).await?, before);
    assert_eq!(retained_issuer(&recovered.pool).await?, issuer);
    recovered.pool.close().await;
    Ok(())
}

#[tokio::test]
async fn source_rejects_current_history_without_rewriting_ledger_or_retained_issuer() -> TestResult
{
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("current-history.sqlite");
    let current = CurrentStore::open(&path).await?;
    let issuer = insert_retained_issuer(&current.pool).await?;
    let before = migration_rows(&current.pool).await?;
    assert_eq!(
        before.iter().map(|row| row.0).collect::<Vec<_>>(),
        [1, 2, 3, 4, 5, 6, 7, 8, 9]
    );
    current.pool.close().await;

    match SourceStore::open(&path).await {
        Err(SourceError::Storage(message)) => {
            assert_eq!(
                message,
                sqlx::migrate::MigrateError::VersionMissing(9).to_string()
            );
        }
        Err(error) => panic!("unexpected Source16d history rejection: {error}"),
        Ok(_) => panic!("Source16d accepted the Current migration history"),
    }

    let recovered = CurrentStore::open(&path).await?;
    assert_eq!(migration_rows(&recovered.pool).await?, before);
    assert_eq!(retained_issuer(&recovered.pool).await?, issuer);
    recovered.pool.close().await;
    Ok(())
}
