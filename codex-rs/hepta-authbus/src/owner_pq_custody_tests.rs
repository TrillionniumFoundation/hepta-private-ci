//! Current accepted-worker custody composed with the restored explicit PQ profile.

use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_contracts::pq_auth::PqNativeSigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::sync::oneshot;

use super::*;
use crate::AuthBusVerifyingKey;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn private_directory() -> TestResult<TempDir> {
    let root = std::env::temp_dir().canonicalize()?;
    let directory = tempfile::tempdir_in(root)?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    Ok(directory)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn accepted_pq_mutation_keeps_both_original_leases_after_caller_cancellation() -> TestResult {
    let database_root = private_directory()?;
    let checkpoint_root = private_directory()?;
    let database = database_root.path().join("authority.sqlite");
    let checkpoint = checkpoint_root.path().join("checkpoint.json");
    let owner = Arc::new(
        AuthBusAuthorityOwner::bootstrap_new_pq(
            &database,
            checkpoint.clone(),
            "authbus-pq-custody",
        )
        .await?,
    );
    let before = std::fs::read(&checkpoint)?;
    let (entered, waiting) = oneshot::channel();
    let (release, released) = oneshot::channel();
    let caller_owner = Arc::clone(&owner);
    let caller = tokio::spawn(async move {
        caller_owner
            .mutate(|| {
                move |host| async move {
                    let _ = entered.send(());
                    released.await.map_err(|_| {
                        AuthBusAuthorityError::Storage("test release was dropped".to_owned())
                    })?;
                    let spki = PqNativeSigningKey::public_spki_from_seed(&[117; 32].into());
                    host.enroll_issuer(
                        IssuerPurpose::Message,
                        IssuerSpec {
                            issuer_id: StableId::new("issuer:cancelled-pq-caller")
                                .map_err(|_| AuthBusAuthorityError::InvalidInput("test issuer"))?,
                            key_epoch: Generation::new(/*value*/ 1)
                                .map_err(|_| AuthBusAuthorityError::InvalidInput("test epoch"))?,
                            verifying_key: AuthBusVerifyingKey::from_pq_spki(&spki)
                                .map_err(|_| AuthBusAuthorityError::InvalidInput("test PQ key"))?,
                        },
                    )
                    .await
                }
            })
            .await
    });
    tokio::time::timeout(Duration::from_secs(5), waiting).await??;
    caller.abort();
    assert!(matches!(caller.await, Err(error) if error.is_cancelled()));
    drop(owner);

    let database_lock = writer_lock_path(&database)?;
    let checkpoint_lock = writer_lock_path(&checkpoint)?;
    assert!(database_lock.is_file());
    assert!(checkpoint_lock.is_file());
    assert!(matches!(
        AuthBusAuthorityOwner::open_pq(&database, checkpoint.clone(), "authbus-pq-custody").await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));
    release.send(()).map_err(|_| {
        std::io::Error::other("the accepted PQ worker stopped before the controlled release")
    })?;
    let reopened = tokio::time::timeout(Duration::from_secs(5), async {
        loop {
            match AuthBusAuthorityOwner::open_pq(
                &database,
                checkpoint.clone(),
                "authbus-pq-custody",
            )
            .await
            {
                Err(AuthBusAuthorityError::WriterLeaseHeld) => tokio::task::yield_now().await,
                result => break result,
            }
        }
    })
    .await??;
    let registration = reopened
        .read()
        .message_issuer(
            &StableId::new("issuer:cancelled-pq-caller")?,
            Generation::new(/*value*/ 1)?,
        )
        .await?;
    assert_eq!(
        registration.verifying_key.algorithm(),
        AuthBusAlgorithm::MlDsa65V2
    );
    assert_eq!(
        registration.verifying_key.as_bytes(),
        PqNativeSigningKey::public_spki_from_seed(&[117; 32].into()).as_slice()
    );
    assert_ne!(std::fs::read(&checkpoint)?, before);
    drop(reopened);
    assert!(!database_lock.exists());
    assert!(!checkpoint_lock.exists());
    Ok(())
}
