#![cfg(test)]

use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use tempfile::TempDir;

use super::AuthBusAuthorityOwner;
use super::LeaseFileIdentity;
use super::writer_lock_path;
use crate::AuthBusAuthorityError;
use crate::AuthorityCheckpoint;
use crate::IssuerLifecycleState;
use crate::IssuerPurpose;
use crate::IssuerSpec;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn private_root() -> TestResult<TempDir> {
    let root = std::env::temp_dir().canonicalize()?;
    let directory = tempfile::tempdir_in(root)?;
    std::fs::set_permissions(
        directory.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )?;
    Ok(directory)
}

async fn fixture() -> TestResult<(TempDir, TempDir, PathBuf, PathBuf, AuthBusAuthorityOwner)> {
    let database_root = private_root()?;
    let checkpoint_root = private_root()?;
    let database = database_root.path().join("authority.sqlite");
    let checkpoint = checkpoint_root.path().join("checkpoint.json");
    let owner = AuthBusAuthorityOwner::bootstrap_new(
        &database,
        checkpoint.clone(),
        "owner-publication-fence-test",
    )
    .await?;
    Ok((database_root, checkpoint_root, database, checkpoint, owner))
}

fn external_checkpoint(path: &Path) -> TestResult<AuthorityCheckpoint> {
    let document: serde_json::Value = serde_json::from_slice(&std::fs::read(path)?)?;
    Ok(AuthorityCheckpoint {
        generation: document["generation"]
            .as_u64()
            .ok_or("checkpoint generation is missing")?,
        digest: document["digest"]
            .as_str()
            .ok_or("checkpoint digest is missing")?
            .parse()?,
    })
}

fn issuer_spec(name: &str) -> TestResult<IssuerSpec> {
    let key = SigningKey::from_bytes(&[96; 32]);
    Ok(IssuerSpec {
        issuer_id: StableId::new(name)?,
        key_epoch: Generation::new(/*value*/ 1)?,
        verifying_key: key.verifying_key().into(),
    })
}

fn remove_owned_fixture_sentinels(database: &Path, checkpoint: &Path) -> TestResult {
    // Only this stopped fixture's two private paths are eligible for explicit
    // recovery. The production owner never removes a stale sentinel for us.
    for protected in [database, checkpoint] {
        let path = writer_lock_path(protected)?;
        if path.try_exists()? {
            std::fs::remove_file(path)?;
        }
    }
    Ok(())
}

#[tokio::test]
async fn restored_directory_permissions_do_not_revive_a_fenced_owner() -> TestResult {
    for (checkpoint_lock, drift) in [false, true].into_iter().flat_map(|checkpoint_lock| {
        ["hardlink", "file-mode", "directory-mode"].map(|drift| (checkpoint_lock, drift))
    }) {
        let (_database_root, _checkpoint_root, database, checkpoint, owner) = fixture().await?;
        let protected = if checkpoint_lock {
            &checkpoint
        } else {
            &database
        };
        let lock = writer_lock_path(protected)?;
        let parent = protected.parent().ok_or("protected parent")?;
        let identity = LeaseFileIdentity::from(&std::fs::symlink_metadata(&lock)?);
        let payload = std::fs::read(&lock)?;
        let alias = lock.with_extension("alias");
        let first = external_checkpoint(&checkpoint)?;
        let before = owner
            .host
            .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
            .await?;

        match drift {
            "hardlink" => std::fs::hard_link(&lock, &alias)?,
            "file-mode" => {
                std::fs::set_permissions(&lock, std::fs::Permissions::from_mode(/*mode*/ 0o644))?;
            }
            "directory-mode" => {
                std::fs::set_permissions(parent, std::fs::Permissions::from_mode(/*mode*/ 0o755))?;
            }
            _ => unreachable!(),
        }
        let rejected = owner.admin().sync_checkpoint().await;
        match drift {
            "hardlink" => std::fs::remove_file(&alias)?,
            "file-mode" => {
                std::fs::set_permissions(&lock, std::fs::Permissions::from_mode(/*mode*/ 0o600))?;
            }
            "directory-mode" => {
                std::fs::set_permissions(parent, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
            }
            _ => unreachable!(),
        }
        assert!(matches!(
            rejected,
            Err(AuthBusAuthorityError::WriterLeaseLost)
        ));
        if drift == "directory-mode" {
            // Restoring only the directory must not change the lease file's ctime
            // or otherwise make a metadata mismatch mask the missing sticky fence.
            assert!(LeaseFileIdentity::from(&std::fs::symlink_metadata(&lock)?) == identity);
        } else {
            // Link and file-mode changes legitimately update ctime. Check the
            // retained inode, restored attributes and payload instead.
            let restored = LeaseFileIdentity::from(&std::fs::symlink_metadata(&lock)?);
            assert_eq!(
                (
                    restored.device,
                    restored.inode,
                    restored.links,
                    restored.mode
                ),
                (
                    identity.device,
                    identity.inode,
                    identity.links,
                    identity.mode
                )
            );
            assert_eq!(std::fs::read(&lock)?, payload);
        }
        assert!(matches!(
            owner.state.lease.assert_current(),
            Err(AuthBusAuthorityError::WriterLeaseLost)
        ));
        assert!(matches!(
            owner
                .admin()
                .enroll_issuer(IssuerPurpose::Message, issuer_spec("issuer:not-entered")?,)
                .await,
            Err(AuthBusAuthorityError::WriterLeaseLost)
        ));
        assert_eq!(
            owner
                .host
                .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
                .await?,
            before
        );
        assert_eq!(external_checkpoint(&checkpoint)?, first);

        owner.host.close().await;
        drop(owner);
        assert!(lock.try_exists()?);
        assert!(matches!(
            AuthBusAuthorityOwner::open(
                &database,
                checkpoint.clone(),
                "owner-publication-fence-test",
            )
            .await,
            Err(AuthBusAuthorityError::WriterLeaseHeld)
        ));
        remove_owned_fixture_sentinels(&database, &checkpoint)?;
        let reopened = AuthBusAuthorityOwner::open(
            &database,
            checkpoint.clone(),
            "owner-publication-fence-test",
        )
        .await?;
        assert_eq!(external_checkpoint(&checkpoint)?, first);
        reopened
            .admin()
            .enroll_issuer(IssuerPurpose::Message, issuer_spec("issuer:not-entered")?)
            .await?;
        assert_eq!(
            external_checkpoint(&checkpoint)?.generation,
            first.generation + 1
        );
        reopened.host.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn lease_replacement_during_mutation_does_not_publish_committed_state() -> TestResult {
    for checkpoint_lock in [false, true] {
        let (_database_root, _checkpoint_root, database, checkpoint, owner) = fixture().await?;
        let protected = if checkpoint_lock {
            &checkpoint
        } else {
            &database
        };
        let lock = writer_lock_path(protected)?;
        let retired = lock.with_extension("retired");
        let replaced_lock = lock.clone();
        let retired_lock = retired.clone();
        let spec = issuer_spec("issuer:interrupted-lock")?;
        let issuer_id = spec.issuer_id.clone();
        let epoch = spec.key_epoch;
        let first = external_checkpoint(&checkpoint)?;
        let result = owner
            .mutate(|| {
                move |host| async move {
                    std::fs::rename(replaced_lock, retired_lock)
                        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
                    // This real host operation commits SQLite before its
                    // finish path attempts external checkpoint publication.
                    host.enroll_issuer(IssuerPurpose::Message, spec).await
                }
            })
            .await;
        assert!(matches!(
            result,
            Err(AuthBusAuthorityError::WriterLeaseLost)
        ));
        assert_eq!(external_checkpoint(&checkpoint)?, first);
        let unpublished = owner
            .host
            .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
            .await?;
        assert_eq!(unpublished.checkpoint, first);
        assert!(unpublished.checkpoint_dirty);
        assert_ne!(unpublished.frontier_digest, first.digest);
        assert_eq!(
            owner
                .host
                .issuer_record(IssuerPurpose::Message, &issuer_id, epoch)
                .await?
                .state,
            IssuerLifecycleState::Active
        );
        assert!(matches!(
            owner.admin().sync_checkpoint().await,
            Err(AuthBusAuthorityError::WriterLeaseLost)
        ));
        assert!(!lock.try_exists()?);
        assert!(retired.try_exists()?);

        owner.host.close().await;
        drop(owner);
        remove_owned_fixture_sentinels(&database, &checkpoint)?;
        std::fs::remove_file(&retired)?;
        let reopened = AuthBusAuthorityOwner::open(
            &database,
            checkpoint.clone(),
            "owner-publication-fence-test",
        )
        .await?;
        let recovered = external_checkpoint(&checkpoint)?;
        assert_eq!(recovered.generation, first.generation + 1);
        let snapshot = reopened
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
            .await?;
        assert_eq!(snapshot.checkpoint, recovered);
        assert_eq!(snapshot.frontier_digest, recovered.digest);
        assert!(!snapshot.checkpoint_dirty);
        assert_eq!(
            reopened
                .read()
                .issuer_record(IssuerPurpose::Message, &issuer_id, epoch)
                .await?
                .state,
            IssuerLifecycleState::Active
        );
        reopened.host.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn retained_host_keeps_the_same_writer_lease_until_it_is_closed_and_dropped() -> TestResult {
    let (_database_root, _checkpoint_root, database, checkpoint, owner) = fixture().await?;
    let first = external_checkpoint(&checkpoint)?;
    let retained = Arc::clone(&owner.host);
    drop(owner);
    assert!(matches!(
        AuthBusAuthorityOwner::open(
            &database,
            checkpoint.clone(),
            "owner-publication-fence-test",
        )
        .await,
        Err(AuthBusAuthorityError::WriterLeaseHeld)
    ));
    retained.sync_checkpoint().await?;
    assert_eq!(external_checkpoint(&checkpoint)?, first);
    retained.close().await;
    drop(retained);
    let reopened = AuthBusAuthorityOwner::open(
        &database,
        checkpoint.clone(),
        "owner-publication-fence-test",
    )
    .await?;
    reopened
        .admin()
        .enroll_issuer(
            IssuerPurpose::Message,
            issuer_spec("issuer:after-retained-host")?,
        )
        .await?;
    assert_eq!(
        external_checkpoint(&checkpoint)?.generation,
        first.generation + 1
    );
    reopened.host.close().await;
    Ok(())
}

#[tokio::test]
async fn observation_keeps_confirmed_commit_separate_from_publication_fence() -> TestResult {
    for checkpoint_lock in [false, true] {
        let (_database_root, _checkpoint_root, database, checkpoint, owner) = fixture().await?;
        let protected = if checkpoint_lock {
            &checkpoint
        } else {
            &database
        };
        let lock = writer_lock_path(protected)?;
        let retired = lock.with_extension("retired");
        let replaced_lock = lock.clone();
        let retired_lock = retired.clone();
        let spec = issuer_spec("issuer:interrupted-lock")?;
        let issuer_id = spec.issuer_id.clone();
        let epoch = spec.key_epoch;
        let first = external_checkpoint(&checkpoint)?;
        let observation = owner.mutation_observation();
        let result = observation
            .scope(owner.mutate(|| {
                move |host| async move {
                    std::fs::rename(replaced_lock, retired_lock)
                        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
                    // This real host operation commits SQLite before its
                    // finish path attempts external checkpoint publication.
                    host.enroll_issuer(IssuerPurpose::Message, spec).await
                }
            }))
            .await;
        let observed = observation.snapshot();
        assert_eq!(
            observed.disposition,
            Some(crate::AuthBusMutationDisposition::Committed)
        );
        assert_eq!(observed.returned_success, Some(false));
        assert!(observed.owner_fenced);
        assert!(observed.checkpoint_pending);
        assert!(matches!(
            result,
            Err(AuthBusAuthorityError::WriterLeaseLost)
        ));
        assert_eq!(external_checkpoint(&checkpoint)?, first);
        let unpublished = owner
            .host
            .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
            .await?;
        assert_eq!(unpublished.checkpoint, first);
        assert!(unpublished.checkpoint_dirty);
        assert_ne!(unpublished.frontier_digest, first.digest);
        assert_eq!(
            owner
                .host
                .issuer_record(IssuerPurpose::Message, &issuer_id, epoch)
                .await?
                .state,
            IssuerLifecycleState::Active
        );
        assert!(matches!(
            owner.admin().sync_checkpoint().await,
            Err(AuthBusAuthorityError::WriterLeaseLost)
        ));
        assert!(!lock.try_exists()?);
        assert!(retired.try_exists()?);

        owner.host.close().await;
        drop(owner);
        remove_owned_fixture_sentinels(&database, &checkpoint)?;
        std::fs::remove_file(&retired)?;
        let reopened = AuthBusAuthorityOwner::open(
            &database,
            checkpoint.clone(),
            "owner-publication-fence-test",
        )
        .await?;
        let recovered = external_checkpoint(&checkpoint)?;
        assert_eq!(recovered.generation, first.generation + 1);
        let snapshot = reopened
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
            .await?;
        assert_eq!(snapshot.checkpoint, recovered);
        assert_eq!(snapshot.frontier_digest, recovered.digest);
        assert!(!snapshot.checkpoint_dirty);
        assert_eq!(
            reopened
                .read()
                .issuer_record(IssuerPurpose::Message, &issuer_id, epoch)
                .await?
                .state,
            IssuerLifecycleState::Active
        );
        reopened.host.close().await;
    }
    Ok(())
}
