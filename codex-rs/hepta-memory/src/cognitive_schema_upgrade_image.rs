use std::path::Path;
use std::path::PathBuf;

use codex_hepta_contracts::Sha256Digest;
use codex_state::SqliteConfig;
use sqlx::SqlitePool;

use super::CognitiveRecoveryAnchor;
use super::CognitiveRecoveryError;
use super::profile;
use super::profile::SchemaProfile;
use super::profile::indeterminate;
use crate::cognitive_store::gate::CognitiveCommitGate;
use crate::cognitive_store::protect_database_file;
use crate::cognitive_store::recovered_database_filename;
use crate::cognitive_store::recovery::cleanup_candidate_sidecars;
use crate::cognitive_store::recovery::cleanup_recovery_candidate;
use crate::cognitive_store::recovery::recovery_error;
use crate::cognitive_store::valid_recovered_database_filename;
use crate::cognitive_store::verify_store;

const PREPARED_DATABASE_PREFIX: &str = ".cognitive-upgrade-prepared-v1-";

pub(super) fn valid_prepared_database_filename(value: &str) -> bool {
    value
        .strip_prefix(PREPARED_DATABASE_PREFIX)
        .is_some_and(valid_recovered_database_filename)
}

pub(super) struct UpgradeImage {
    pub(super) path: PathBuf,
    pub(super) pool: SqlitePool,
    pub(super) commit_gate: CognitiveCommitGate,
}

impl UpgradeImage {
    pub(super) async fn close(self) -> PathBuf {
        self.pool.close().await;
        self.path
    }

    pub(super) async fn discard(self) {
        self.pool.close().await;
        cleanup_recovery_candidate(&self.path);
    }
}

/// SQLite opens only a new descriptor-bound copy. The suspect source and its
/// sidecars are never repaired, migrated, checkpointed, or opened by SQLite.
pub(super) async fn copy_verified(
    config: &SqliteConfig,
    root: &Path,
    source: &Path,
    expected: &CognitiveRecoveryAnchor,
    fence: &Sha256Digest,
    schema: &SchemaProfile,
    prepared: bool,
) -> Result<UpgradeImage, CognitiveRecoveryError> {
    let guard = config
        .bind_existing_recovery_database(source)
        .map_err(recovery_error)?;
    // An unactivated upgrade image is not an active generation. Keep
    // its exact host-bound image out of the recovered-generation namespace so
    // an absent first pointer still resolves the unchanged legacy source.
    // Activation copies into the original namespace before pointer publication.
    let filename = recovered_database_filename(expected, fence);
    let filename = if prepared {
        format!("{PREPARED_DATABASE_PREFIX}{filename}")
    } else {
        filename
    };
    let path = root.join(filename);
    config
        .materialize_identity_bound_recovery_copy(&guard, &path)
        .map_err(recovery_error)?;
    let commit_gate = CognitiveCommitGate::default();
    let pool_gate = commit_gate.clone();
    let pool = match config
        .open_durable_evidence_pool_guarded(&path, move || pool_gate.commit_allowed())
        .await
    {
        Ok(pool) => pool,
        Err(error) => {
            cleanup_recovery_candidate(&path);
            return Err(indeterminate(error));
        }
    };
    let result = profile::capture_verified(&pool, &expected.owner_agent_id, schema).await;
    match result {
        Ok(observed) if observed == *expected => Ok(UpgradeImage {
            path,
            pool,
            commit_gate,
        }),
        result => {
            pool.close().await;
            cleanup_recovery_candidate(&path);
            Err(match result {
                Err(error) => error,
                Ok(_) => CognitiveRecoveryError::AccessDenied(
                    "upgrade image differs from the independently retained exact cut".into(),
                ),
            })
        }
    }
}

/// Full checkpoint and reopen must preserve the newly captured logical cut,
/// including every current table and the exact compiled migration ledger.
pub(super) async fn seal_current(
    config: &SqliteConfig,
    root: &Path,
    image: UpgradeImage,
    expected: &CognitiveRecoveryAnchor,
) -> Result<UpgradeImage, CognitiveRecoveryError> {
    let path = image.close().await;
    let result = async {
        config
            .checkpoint_private_recovery_database(&path)
            .await
            .map_err(indeterminate)?;
        cleanup_candidate_sidecars(&path)?;
        protect_database_file(&path).map_err(indeterminate)?;
        std::fs::File::open(&path)
            .and_then(|file| file.sync_all())
            .map_err(indeterminate)?;
        #[cfg(unix)]
        let directory_sync = std::fs::File::open(root)
            .and_then(|directory| directory.sync_all())
            .map_err(indeterminate);
        #[cfg(not(unix))]
        let directory_sync: Result<(), CognitiveRecoveryError> =
            Err(CognitiveRecoveryError::Unavailable(format!(
                "schema upgrade directory durability is not qualified for {}",
                root.display(),
            )));
        directory_sync?;
        let commit_gate = CognitiveCommitGate::default();
        let pool_gate = commit_gate.clone();
        let pool = config
            .open_durable_evidence_pool_guarded(&path, move || pool_gate.commit_allowed())
            .await
            .map_err(indeterminate)?;
        let checked = async {
            verify_store(&pool, &expected.owner_agent_id)
                .await
                .map_err(indeterminate)?;
            let observed =
                profile::capture_verified(&pool, &expected.owner_agent_id, &profile::current()?)
                    .await?;
            if observed != *expected {
                return Err(CognitiveRecoveryError::Indeterminate(
                    "upgrade cut changed across checkpoint/reopen".into(),
                ));
            }
            Ok(())
        }
        .await;
        if let Err(error) = checked {
            pool.close().await;
            return Err(error);
        }
        Ok(UpgradeImage {
            path: path.clone(),
            pool,
            commit_gate,
        })
    }
    .await;
    if result.is_err() {
        cleanup_recovery_candidate(&path);
    }
    result
}
