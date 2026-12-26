#![cfg(test)]

use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use tempfile::TempDir;
use tokio::task::JoinSet;

use super::AuthBusAuthorityOwner;
use crate::AuthBusAuthorityError;
use crate::AuthorityCheckpoint;
use crate::PolicyEffect;
use crate::PolicySpec;
use crate::TrustedTimeSample;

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

async fn fixture() -> TestResult<(TempDir, TempDir, PathBuf, AuthBusAuthorityOwner)> {
    let database_root = private_root()?;
    let checkpoint_root = private_root()?;
    let database = database_root.path().join("authority.sqlite");
    let checkpoint = checkpoint_root.path().join("checkpoint.json");
    let owner = AuthBusAuthorityOwner::bootstrap_new(
        &database,
        checkpoint.clone(),
        "owner-serialization-test",
    )
    .await?;
    Ok((database_root, checkpoint_root, checkpoint, owner))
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

fn policy(name: String) -> PolicySpec {
    let scope_digest = Digest32::of_bytes(name.as_bytes());
    PolicySpec {
        policy_id: StableId::new(name).expect("policy identity"),
        principal: StableId::new("principal:host").expect("principal identity"),
        action: StableId::new("action:host").expect("action identity"),
        scope_digest,
        effect: PolicyEffect::Allow,
        not_before_ms: 1,
        expires_at_ms: 20_000,
    }
}

fn time(wall_time_ms: u64, source_revision: u64) -> TrustedTimeSample {
    TrustedTimeSample::new(
        wall_time_ms,
        source_revision,
        Digest32::of_bytes(format!("host-time:{wall_time_ms}:{source_revision}").as_bytes()),
    )
    .expect("fixture trusted time")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn concurrent_mutations_and_public_sync_publish_one_valid_frontier() -> TestResult {
    let (_database_root, _checkpoint_root, checkpoint, owner) = fixture().await?;
    let owner = Arc::new(owner);
    let initial = external_checkpoint(&checkpoint)?;
    let mut tasks = JoinSet::new();
    for index in 0..32 {
        let owner = Arc::clone(&owner);
        tasks.spawn(async move {
            let created = owner
                .admin()
                .create_policy(
                    policy(format!("policy:parallel:{index}")),
                    time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
                )
                .await?;
            owner.admin().sync_checkpoint().await?;
            Ok::<_, AuthBusAuthorityError>(created)
        });
    }
    while let Some(result) = tasks.join_next().await {
        result??;
    }
    let snapshot = owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
        .await?;
    let external = external_checkpoint(&checkpoint)?;
    assert_eq!(snapshot.checkpoint, external);
    assert_eq!(snapshot.frontier_digest, external.digest);
    assert_eq!(external.generation, initial.generation + 32);
    assert_eq!(
        (snapshot.checkpoint_dirty, snapshot.recovery_required),
        (false, false)
    );
    Ok(())
}

#[tokio::test]
async fn published_successor_is_reconciled_before_the_next_mutation() -> TestResult {
    let (_database_root, _checkpoint_root, checkpoint, owner) = fixture().await?;
    let previous = external_checkpoint(&checkpoint)?;
    owner.host.fail_after_external_replace_once();
    let first = owner
        .admin()
        .create_policy(
            policy("policy:before-cut".to_owned()),
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await;
    assert!(matches!(
        first,
        Err(AuthBusAuthorityError::Storage(ref message))
            if message == "injected crash after external checkpoint publication"
    ));
    let interrupted = owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
        .await?;
    let published = external_checkpoint(&checkpoint)?;
    assert_eq!(interrupted.checkpoint, previous);
    assert!(interrupted.checkpoint_dirty);
    assert_eq!(published.generation, previous.generation + 1);
    assert_eq!(published.digest, interrupted.frontier_digest);
    // No explicit sync or reopen is inserted: the next real queued mutation
    // must reconcile the exact published successor before changing SQLite.
    owner
        .admin()
        .create_policy(
            policy("policy:after-cut".to_owned()),
            time(/*wall_time_ms*/ 2_000, /*source_revision*/ 2),
        )
        .await?;
    let snapshot = owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 2_000)
        .await?;
    assert_eq!(snapshot.checkpoint.generation, previous.generation + 2);
    assert_eq!(snapshot.checkpoint.digest, snapshot.frontier_digest);
    assert_eq!(snapshot.checkpoint, external_checkpoint(&checkpoint)?);
    assert!(!snapshot.checkpoint_dirty);
    Ok(())
}

#[tokio::test]
async fn invalid_external_frontier_is_rejected_before_the_queued_mutation() -> TestResult {
    let (_database_root, _checkpoint_root, checkpoint, owner) = fixture().await?;
    let before = owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
        .await?;
    let original = std::fs::read(&checkpoint)?;
    let mut document: serde_json::Value = serde_json::from_slice(&original)?;
    document["generation"] = serde_json::json!(before.checkpoint.generation + 2);
    let unrelated = serde_json::to_vec(&document)?;
    std::fs::write(&checkpoint, &unrelated)?;
    let result = owner
        .admin()
        .create_policy(
            policy("policy:not-entered".to_owned()),
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await;
    assert!(matches!(
        result,
        Err(AuthBusAuthorityError::RollbackDetected)
    ));
    assert_eq!(
        owner
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
            .await?,
        before
    );
    assert_eq!(std::fs::read(&checkpoint)?, unrelated);
    // Restore only this owned fixture's original witness. Reusing the same
    // policy identity succeeds only if the rejected command never entered it.
    std::fs::write(&checkpoint, &original)?;
    let created = owner
        .admin()
        .create_policy(
            policy("policy:not-entered".to_owned()),
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await?;
    assert_eq!(created.policy_id.as_str(), "policy:not-entered");
    let after = owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
        .await?;
    assert_eq!(
        after.checkpoint.generation,
        before.checkpoint.generation + 1
    );
    assert_eq!(after.checkpoint.digest, after.frontier_digest);
    assert!(!after.checkpoint_dirty);
    Ok(())
}

#[tokio::test]
async fn mutation_error_still_publishes_committed_trusted_time() -> TestResult {
    let (_database_root, _checkpoint_root, checkpoint, owner) = fixture().await?;
    let initial = external_checkpoint(&checkpoint)?;
    let result = owner
        .admin()
        .replace_policy(
            policy("policy:missing".to_owned()),
            /*expected_revision*/ 1,
            time(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
        )
        .await;
    assert!(matches!(result, Err(AuthBusAuthorityError::NotFound)));
    let snapshot = owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
        .await?;
    assert_eq!(snapshot.checkpoint.generation, initial.generation + 1);
    assert_eq!(snapshot.frontier_digest, snapshot.checkpoint.digest);
    assert!(!snapshot.checkpoint_dirty);
    assert_ne!(snapshot.frontier_digest, initial.digest);
    assert_eq!(snapshot.checkpoint, external_checkpoint(&checkpoint)?);
    Ok(())
}
