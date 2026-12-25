use super::*;

use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;

use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn private_tempdir() -> TestResult<TempDir> {
    let root = std::env::temp_dir().canonicalize()?;
    let directory = tempfile::tempdir_in(root)?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    Ok(directory)
}

async fn fixture() -> TestResult<(TempDir, TempDir, PathBuf, PathBuf, AuthBusAuthorityOwner)> {
    let database_root = private_tempdir()?;
    let checkpoint_root = private_tempdir()?;
    let database = database_root.path().join("authority.sqlite");
    let checkpoint = checkpoint_root.path().join("authority-checkpoint.json");
    let owner =
        AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint.clone(), "authbus-owner-test")
            .await?;
    Ok((database_root, checkpoint_root, database, checkpoint, owner))
}

#[tokio::test]
async fn writer_lease_fences_a_second_owner_and_releases_on_drop() -> TestResult {
    let (_database_root, _checkpoint_root, database, checkpoint, owner) = fixture().await?;
    let second =
        AuthBusAuthorityOwner::open(&database, checkpoint.clone(), "authbus-owner-test").await;
    assert!(matches!(
        second,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));

    drop(owner);
    let reopened = AuthBusAuthorityOwner::open(&database, checkpoint, "authbus-owner-test").await;
    assert!(
        reopened.is_ok(),
        "normal owner drop must release the writer lease"
    );
    Ok(())
}

#[tokio::test]
async fn stale_writer_lease_fails_closed_until_explicitly_recovered() -> TestResult {
    let (_database_root, _checkpoint_root, database, checkpoint, owner) = fixture().await?;
    drop(owner);

    let lock_path = writer_lock_path(&checkpoint).expect("writer lock path");
    let mut lock = OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(&lock_path)
        .expect("create stale lock");
    lock.write_all(b"{\"stale\":true}")
        .expect("write stale lock");
    lock.sync_all().expect("sync stale lock");

    assert!(matches!(
        AuthBusAuthorityOwner::open(&database, checkpoint.clone(), "authbus-owner-test",).await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));

    std::fs::remove_file(lock_path).expect("operator removes verified stale lock");
    AuthBusAuthorityOwner::open(&database, checkpoint, "authbus-owner-test")
        .await
        .expect("open after explicit stale-lock recovery");
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn concurrent_mutations_are_serialized_through_one_checkpoint_publisher() -> TestResult {
    let (_database_root, _checkpoint_root, database, checkpoint, owner) = fixture().await?;
    let owner = Arc::new(owner);
    let mut tasks = Vec::new();
    for index in 0_u8..32 {
        let owner = Arc::clone(&owner);
        tasks.push(tokio::spawn(async move {
            let key = SigningKey::from_bytes(&[index.saturating_add(1); 32]);
            owner
                .admin()
                .enroll_issuer(
                    IssuerPurpose::Message,
                    IssuerSpec {
                        issuer_id: StableId::new(format!("issuer:concurrent:{index}"))
                            .expect("issuer id"),
                        key_epoch: Generation::new(/*value*/ 1).expect("generation"),
                        verifying_key: key.verifying_key().into(),
                    },
                )
                .await
        }));
    }
    for task in tasks {
        task.await
            .expect("task join")
            .expect("serialized issuer enrollment");
    }
    owner
        .admin()
        .sync_checkpoint()
        .await
        .expect("checkpoint synchronized");

    drop(owner);
    AuthBusAuthorityOwner::open(&database, checkpoint, "authbus-owner-test")
        .await
        .expect("concurrent owner state reopens without false rollback");
    Ok(())
}

#[tokio::test]
async fn crash_after_external_publication_is_reconciled_without_replaying_mutation() -> TestResult {
    let (_database_root, _checkpoint_root, database, checkpoint, owner) = fixture().await?;
    owner.host.fail_after_external_replace_once();
    let key = SigningKey::from_bytes(&[77; 32]);
    let result = owner
        .admin()
        .enroll_issuer(
            IssuerPurpose::Message,
            IssuerSpec {
                issuer_id: StableId::new("issuer:crash-window").expect("issuer id"),
                key_epoch: Generation::new(/*value*/ 1).expect("generation"),
                verifying_key: key.verifying_key().into(),
            },
        )
        .await;
    assert!(
        matches!(result, Err(AuthBusAuthorityError::Storage(ref message))
            if message.contains("injected crash")),
        "the mutation commits but the injected publication window must surface"
    );

    owner
        .admin()
        .sync_checkpoint()
        .await
        .expect("reconcile external successor into the local checkpoint");
    drop(owner);
    AuthBusAuthorityOwner::open(&database, checkpoint, "authbus-owner-test")
        .await
        .expect("reconciled crash window reopens");
    Ok(())
}

#[tokio::test]
async fn database_lease_fences_independent_checkpoint_names() -> TestResult {
    let (_database_root, _checkpoint_root, database, checkpoint, _owner) = fixture().await?;
    let second_root = private_tempdir()?;
    let second_checkpoint = second_root.path().join("second-checkpoint.json");
    std::fs::copy(&checkpoint, &second_checkpoint).expect("copy existing witness");
    assert!(matches!(
        AuthBusAuthorityOwner::open(&database, second_checkpoint.clone(), "authbus-owner-test")
            .await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));
    assert!(
        !writer_lock_path(&second_checkpoint)
            .expect("second lease path")
            .exists()
    );
    Ok(())
}

#[tokio::test]
async fn bootstrap_does_not_create_files_while_an_owner_lease_is_held() -> TestResult {
    let database_root = private_tempdir()?;
    let checkpoint_root = private_tempdir()?;
    let database = database_root.path().join("authority.sqlite");
    let checkpoint = checkpoint_root.path().join("checkpoint.json");
    let _lease = AuthorityWriterLease::acquire(&checkpoint, &database, "authbus-owner-test")
        .expect("hold constructor ownership");
    assert!(matches!(
        AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint.clone(), "authbus-owner-test")
            .await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));
    assert!(!database.exists());
    assert!(!checkpoint.exists());
    Ok(())
}

#[tokio::test]
async fn bootstrap_refuses_preexisting_sqlite_companions() -> TestResult {
    let database_root = private_tempdir()?;
    let checkpoint_root = private_tempdir()?;
    let database = database_root.path().join("authority.sqlite");
    let checkpoint = checkpoint_root.path().join("checkpoint.json");
    let wal = database_companion_path(&database, "-wal");
    let mut file = OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(&wal)
        .expect("create retained companion");
    file.write_all(b"retained companion")
        .expect("write retained companion");
    file.sync_all().expect("sync retained companion");
    assert!(matches!(
        AuthBusAuthorityOwner::bootstrap_new(&database, checkpoint.clone(), "authbus-owner-test")
            .await,
        Err(AuthBusAuthorityError::AlreadyExists)
    ));
    assert!(!database.exists());
    assert!(!checkpoint.exists());
    assert_eq!(
        std::fs::read(wal).expect("read retained companion"),
        b"retained companion"
    );
    Ok(())
}

#[tokio::test]
async fn owner_drop_releases_both_database_and_checkpoint_leases() -> TestResult {
    let (_database_root, _checkpoint_root, database, checkpoint, owner) = fixture().await?;
    let database_lock = writer_lock_path(&database).expect("database lease path");
    let checkpoint_lock = writer_lock_path(&checkpoint).expect("checkpoint lease path");
    assert!(database_lock.is_file());
    assert!(checkpoint_lock.is_file());
    drop(owner);
    assert!(!database_lock.exists());
    assert!(!checkpoint_lock.exists());
    AuthBusAuthorityOwner::open(&database, checkpoint, "authbus-owner-test")
        .await
        .expect("reopen after both leases are released");
    Ok(())
}

#[tokio::test]
async fn nonprivate_database_is_rejected_before_sqlite_initialization() -> TestResult {
    let (_database_root, _checkpoint_root, _database, checkpoint, owner) = fixture().await?;
    drop(owner);
    let candidate_root = private_tempdir()?;
    let candidate = candidate_root.path().join("uninitialized.sqlite");
    OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(&candidate)
        .expect("create empty database file");
    std::fs::set_permissions(&candidate, std::fs::Permissions::from_mode(0o644))
        .expect("set nonprivate database permissions");
    assert!(matches!(
        AuthBusAuthorityOwner::open(&candidate, checkpoint, "authbus-owner-test").await,
        Err(AuthBusAuthorityError::UnsafeCheckpoint)
    ));
    assert_eq!(
        std::fs::metadata(&candidate)
            .expect("database metadata")
            .len(),
        0
    );
    assert!(!database_companion_path(&candidate, "-wal").exists());
    assert!(!database_companion_path(&candidate, "-shm").exists());
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn accepted_mutation_retains_both_leases_and_finishes_after_caller_cancellation() -> TestResult
{
    let (_database_root, _checkpoint_root, database, checkpoint, owner) = fixture().await?;
    let before = std::fs::read(&checkpoint)?;
    let owner = Arc::new(owner);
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
                    let key = SigningKey::from_bytes(&[91; 32]);
                    host.enroll_issuer(
                        IssuerPurpose::Message,
                        IssuerSpec {
                            issuer_id: StableId::new("issuer:cancelled-caller").expect("issuer id"),
                            key_epoch: Generation::new(/*value*/ 1).expect("generation"),
                            verifying_key: key.verifying_key().into(),
                        },
                    )
                    .await
                }
            })
            .await
    });
    tokio::time::timeout(std::time::Duration::from_secs(5), waiting).await??;
    caller.abort();
    assert!(
        caller
            .await
            .expect_err("caller was cancelled")
            .is_cancelled()
    );
    drop(owner);

    let database_lock = writer_lock_path(&database)?;
    let checkpoint_lock = writer_lock_path(&checkpoint)?;
    assert!(database_lock.is_file());
    assert!(checkpoint_lock.is_file());
    assert!(matches!(
        AuthBusAuthorityOwner::open(&database, checkpoint.clone(), "authbus-owner-test").await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));
    release.send(()).expect("accepted worker is still waiting");
    let reopened = tokio::time::timeout(std::time::Duration::from_secs(5), async {
        loop {
            match AuthBusAuthorityOwner::open(&database, checkpoint.clone(), "authbus-owner-test")
                .await
            {
                Err(AuthBusAuthorityError::WriterLeaseHeld) => tokio::task::yield_now().await,
                result => break result,
            }
        }
    })
    .await??;
    reopened
        .read()
        .message_issuer(
            &StableId::new("issuer:cancelled-caller").expect("issuer id"),
            Generation::new(/*value*/ 1).expect("generation"),
        )
        .await?;
    assert_ne!(std::fs::read(&checkpoint)?, before);
    drop(reopened);
    assert!(!database_lock.exists());
    assert!(!checkpoint_lock.exists());
    Ok(())
}

#[tokio::test]
async fn read_port_keeps_the_committed_checkpoint_and_requires_the_live_lease() -> TestResult {
    let (_database_root, _checkpoint_root, _database, checkpoint, owner) = fixture().await?;
    let key = SigningKey::from_bytes(&[81; 32]);
    owner
        .admin()
        .enroll_issuer(
            IssuerPurpose::Message,
            IssuerSpec {
                issuer_id: StableId::new("issuer:diagnostics")?,
                key_epoch: Generation::new(/*value*/ 1)?,
                verifying_key: key.verifying_key().into(),
            },
        )
        .await?;
    let witness_before = std::fs::read(&checkpoint)?;
    let witness: serde_json::Value = serde_json::from_slice(&witness_before)?;
    let snapshot = owner.read().operational_snapshot(u64::MAX).await?;
    assert_eq!(
        witness["generation"].as_u64(),
        Some(snapshot.checkpoint.generation)
    );
    assert_eq!(
        witness["digest"].as_str(),
        Some(snapshot.checkpoint.digest.to_string().as_str())
    );
    assert_eq!(
        snapshot,
        AuthorityOperationalSnapshot {
            checkpoint: snapshot.checkpoint,
            checkpoint_dirty: false,
            recovery_required: false,
            active_reservations: 0,
            expired_active_reservations: 0,
            indeterminate_reservations: 0,
            oldest_expired_at_ms: None,
            frontier_digest: snapshot.checkpoint.digest,
        }
    );
    assert_eq!(
        owner
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 0)
            .await?,
        snapshot
    );
    assert_eq!(std::fs::read(&checkpoint)?, witness_before);

    std::fs::remove_file(writer_lock_path(&checkpoint)?)?;
    assert!(matches!(
        owner
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 0)
            .await,
        Err(AuthBusAuthorityError::WriterLeaseLost)
    ));
    Ok(())
}

#[tokio::test]
async fn serialized_mutation_cancellation_preserves_single_operation_slot() -> TestResult {
    use std::sync::atomic::AtomicBool;
    use std::sync::atomic::AtomicUsize;
    use std::sync::atomic::Ordering;
    use std::task::Context;
    use std::task::Waker;

    let (_database_root, _checkpoint_root, _database, _checkpoint, owner) = fixture().await?;
    let first_completed = Arc::new(AtomicBool::new(false));
    let queued_completed = Arc::new(AtomicUsize::new(0));
    let (entered, waiting) = oneshot::channel();
    let (release, released) = oneshot::channel();
    let mut first = Box::pin(owner.mutate(|| {
        let completed = Arc::clone(&first_completed);
        move |_host| async move {
            let _ = entered.send(());
            released
                .await
                .map_err(|_| AuthBusAuthorityError::Storage("test release dropped".to_owned()))?;
            completed.store(true, Ordering::SeqCst);
            Ok(())
        }
    }));
    let mut context = Context::from_waker(Waker::noop());
    assert!(first.as_mut().poll(&mut context).is_pending());
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 5), waiting).await??;

    let mut queued = Vec::new();
    for _ in 0..MAX_QUEUED_MUTATIONS {
        let mut request = Box::pin(owner.mutate(|| {
            let completed = Arc::clone(&first_completed);
            let count = Arc::clone(&queued_completed);
            move |_host| async move {
                assert!(
                    completed.load(Ordering::SeqCst),
                    "only one accepted mutation executes at a time"
                );
                count.fetch_add(1, Ordering::SeqCst);
                Ok(())
            }
        }));
        assert!(request.as_mut().poll(&mut context).is_pending());
        queued.push(request);
    }
    let copied = AtomicBool::new(false);
    let mut unaccepted = Box::pin(owner.mutate(|| {
        copied.store(true, Ordering::SeqCst);
        move |_host| async move { Ok(()) }
    }));
    assert!(unaccepted.as_mut().poll(&mut context).is_pending());
    drop(unaccepted);
    assert!(!copied.load(Ordering::SeqCst));
    drop(first);
    assert!(!first_completed.load(Ordering::SeqCst));
    assert_eq!(queued_completed.load(Ordering::SeqCst), 0);
    release
        .send(())
        .expect("accepted operation retains its work");
    for request in queued {
        request.await?;
    }
    assert_eq!(
        queued_completed.load(Ordering::SeqCst),
        MAX_QUEUED_MUTATIONS
    );
    owner.admin().sync_checkpoint().await?;
    Ok(())
}

#[tokio::test]
async fn serialized_mutation_rechecks_lease_and_releases_slot_on_rejection() -> TestResult {
    use std::sync::atomic::AtomicBool;
    use std::sync::atomic::Ordering;
    let (_database_root, _checkpoint_root, _database, checkpoint, owner) = fixture().await?;
    let first = owner
        .mutate(|| {
            let checkpoint = checkpoint.clone();
            move |_host| async move {
                std::fs::remove_file(writer_lock_path(&checkpoint)?)
                    .expect("remove original writer lease during operation");
                Ok(())
            }
        })
        .await;
    assert!(matches!(first, Err(AuthBusAuthorityError::WriterLeaseLost)));
    let entered = Arc::new(AtomicBool::new(false));
    let next = owner
        .mutate(|| {
            let entered = Arc::clone(&entered);
            move |_host| async move {
                entered.store(true, Ordering::SeqCst);
                Ok(())
            }
        })
        .await;
    assert!(matches!(next, Err(AuthBusAuthorityError::WriterLeaseLost)));
    assert!(!entered.load(Ordering::SeqCst));
    Ok(())
}
