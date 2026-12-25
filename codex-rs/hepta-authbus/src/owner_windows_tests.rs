use super::AuthBusAuthorityOwner;
use super::writer_lock_path;
use crate::AuthBusAuthorityError;
use codex_utils_path::create_private_state_child;
use codex_utils_path::create_private_state_directory;
use codex_utils_path::open_existing_private_state_directory;
use pretty_assertions::assert_eq;
use std::io::Write;
use std::path::PathBuf;

struct WindowsOwnerFixture {
    _temporary: tempfile::TempDir,
    database: PathBuf,
    checkpoint: PathBuf,
}

impl WindowsOwnerFixture {
    fn new() -> Result<Self, Box<dyn std::error::Error>> {
        let temporary = tempfile::tempdir()?;
        let database_root = temporary.path().join("database");
        let checkpoint_root = temporary.path().join("checkpoint");
        let database_directory = create_private_state_directory(&database_root)?;
        let checkpoint_directory = create_private_state_directory(&checkpoint_root)?;
        database_directory.sync_all()?;
        checkpoint_directory.sync_all()?;
        let database = database_root.canonicalize()?.join("authority.sqlite3");
        let checkpoint = checkpoint_root.canonicalize()?.join("authority.json");
        Ok(Self {
            _temporary: temporary,
            database,
            checkpoint,
        })
    }
}

#[tokio::test]
async fn windows_owner_classical_and_pq_reopen_through_private_owner_boundary()
-> Result<(), Box<dyn std::error::Error>> {
    for pq in [false, true] {
        let fixture = WindowsOwnerFixture::new()?;
        let owner = if pq {
            AuthBusAuthorityOwner::bootstrap_new_pq(
                &fixture.database,
                fixture.checkpoint.clone(),
                "windows-owner",
            )
            .await?
        } else {
            AuthBusAuthorityOwner::bootstrap_new(
                &fixture.database,
                fixture.checkpoint.clone(),
                "windows-owner",
            )
            .await?
        };
        let before = owner
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 0)
            .await?;
        owner.admin().sync_checkpoint().await?;
        drop(owner);
        let reopened = if pq {
            AuthBusAuthorityOwner::open_pq(
                &fixture.database,
                fixture.checkpoint.clone(),
                "windows-owner",
            )
            .await?
        } else {
            AuthBusAuthorityOwner::open(
                &fixture.database,
                fixture.checkpoint.clone(),
                "windows-owner",
            )
            .await?
        };
        assert_eq!(
            reopened
                .read()
                .operational_snapshot(/*expiry_cutoff_ms*/ 0)
                .await?,
            before
        );
        drop(reopened);
        let wrong_profile = if pq {
            AuthBusAuthorityOwner::open(
                &fixture.database,
                fixture.checkpoint.clone(),
                "windows-owner",
            )
            .await
        } else {
            AuthBusAuthorityOwner::open_pq(
                &fixture.database,
                fixture.checkpoint.clone(),
                "windows-owner",
            )
            .await
        };
        assert!(matches!(
            wrong_profile,
            Err(AuthBusAuthorityError::CryptoProfileMismatch)
        ));
    }
    Ok(())
}

#[tokio::test]
async fn windows_owner_holds_one_writer_and_releases_its_persisted_lease()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = WindowsOwnerFixture::new()?;
    let owner = AuthBusAuthorityOwner::bootstrap_new(
        &fixture.database,
        fixture.checkpoint.clone(),
        "windows-owner",
    )
    .await?;
    assert!(matches!(
        AuthBusAuthorityOwner::open(
            &fixture.database,
            fixture.checkpoint.clone(),
            "windows-owner",
        )
        .await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));
    let lease = writer_lock_path(&fixture.checkpoint)?;
    assert!(lease.is_file());
    drop(owner);
    assert!(!lease.exists());
    let reopened = AuthBusAuthorityOwner::open(
        &fixture.database,
        fixture.checkpoint.clone(),
        "windows-owner",
    )
    .await?;
    drop(reopened);
    Ok(())
}

#[tokio::test]
async fn windows_owner_refuses_unknown_database_and_shared_checkpoint_parent()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = WindowsOwnerFixture::new()?;
    let parent = fixture.database.parent().ok_or("database parent")?;
    let directory = open_existing_private_state_directory(parent)?;
    let mut unknown = create_private_state_child(&directory, "authority.sqlite3")?;
    unknown.write_all(b"unknown-existing-state")?;
    unknown.sync_all()?;
    drop(unknown);
    assert!(matches!(
        AuthBusAuthorityOwner::bootstrap_new(
            &fixture.database,
            fixture.checkpoint.clone(),
            "windows-owner",
        )
        .await,
        Err(AuthBusAuthorityError::AlreadyExists)
    ));
    assert_eq!(std::fs::read(&fixture.database)?, b"unknown-existing-state");
    assert!(!fixture.checkpoint.exists());
    let fresh = parent.join("fresh.sqlite3");
    assert!(matches!(
        AuthBusAuthorityOwner::bootstrap_new(&fresh, parent.join("witness.json"), "windows-owner",)
            .await,
        Err(AuthBusAuthorityError::UnsafeCheckpoint)
    ));
    assert!(!fresh.exists());
    assert!(!parent.join("witness.json").exists());
    Ok(())
}

#[tokio::test]
async fn windows_owner_never_removes_a_replaced_foreign_lease()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = WindowsOwnerFixture::new()?;
    let owner = AuthBusAuthorityOwner::bootstrap_new(
        &fixture.database,
        fixture.checkpoint.clone(),
        "windows-owner",
    )
    .await?;
    let lease = writer_lock_path(&fixture.checkpoint)?;
    let displaced = lease.with_extension("displaced");
    std::fs::rename(&lease, &displaced)?;
    let directory = open_existing_private_state_directory(
        fixture.checkpoint.parent().ok_or("checkpoint parent")?,
    )?;
    let name = lease
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or("lease name")?;
    let mut foreign = create_private_state_child(&directory, name)?;
    foreign.write_all(b"foreign-owner")?;
    foreign.sync_all()?;
    drop(foreign);
    assert!(matches!(
        owner
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 0)
            .await,
        Err(AuthBusAuthorityError::WriterLeaseLost)
    ));
    drop(owner);
    assert_eq!(std::fs::read(&lease)?, b"foreign-owner");
    assert!(displaced.is_file());
    Ok(())
}
