//! Strict provider-inclusive recovery snapshots. V1 callers keep their original
//! wire contract; V3 binds all component reads and identity admission atomically.

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;
use sqlx::Sqlite;
use sqlx::Transaction;

use crate::EvidenceError;
use crate::HeptaEvidenceStore;
use crate::recovery_frontier::validate_recovery_store_id;
use crate::schema_validation::classify_sqlx_error;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct EvidenceRecoverySnapshotV3 {
    pub schema_version: u32,
    pub database_lineage: String,
    pub migration_set_sha256: Sha256Digest,
    pub qualification_max_seq: u64,
    pub qualification_frontier_sha256: Sha256Digest,
    pub authbus_replay_frontier_sha256: Sha256Digest,
    pub provider_effect_rows: u64,
    pub provider_effect_frontier_sha256: Sha256Digest,
    pub provider_invocation_rows: u64,
    pub provider_invocation_frontier_sha256: Sha256Digest,
}

impl HeptaEvidenceStore {
    pub async fn recovery_snapshot_v3(&self) -> Result<EvidenceRecoverySnapshotV3, EvidenceError> {
        let mut transaction = self.pool.begin().await.map_err(classify_sqlx_error)?;
        let snapshot = Self::recovery_snapshot_v3_in_transaction(&mut transaction).await?;
        transaction.commit().await.map_err(classify_sqlx_error)?;
        Ok(snapshot)
    }

    /// Admit an independently authenticated checkpoint under the same SQLite
    /// writer reservation as every frontier read and the store identity write.
    pub async fn bind_recovery_store_id_at_snapshot_v3(
        &self,
        store_id: &str,
        expected: &EvidenceRecoverySnapshotV3,
    ) -> Result<(), EvidenceError> {
        validate_recovery_store_id(store_id)?;
        let mut transaction = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(classify_sqlx_error)?;
        if Self::recovery_snapshot_v3_in_transaction(&mut transaction).await? != *expected {
            return Err(EvidenceError::InvalidRecord(
                "local evidence/provider/replay frontier does not match the signed checkpoint"
                    .to_string(),
            ));
        }
        Self::bind_store_id_in_transaction(&mut transaction, store_id).await?;
        transaction.commit().await.map_err(classify_sqlx_error)
    }

    async fn recovery_snapshot_v3_in_transaction(
        transaction: &mut Transaction<'_, Sqlite>,
    ) -> Result<EvidenceRecoverySnapshotV3, EvidenceError> {
        let base = Self::recovery_snapshot_in_transaction(transaction).await?;
        let (provider_effect_rows, provider_effect_frontier_sha256) =
            crate::recovery_effect_frontier::snapshot(&mut **transaction).await?;
        let (provider_invocation_rows, provider_invocation_frontier_sha256) =
            crate::recovery_invocation_frontier::snapshot(&mut **transaction).await?;
        Ok(EvidenceRecoverySnapshotV3 {
            schema_version: 3,
            database_lineage: base.database_lineage,
            migration_set_sha256: base.migration_set_sha256,
            qualification_max_seq: base.qualification_max_seq,
            qualification_frontier_sha256: base.qualification_frontier_sha256,
            authbus_replay_frontier_sha256: base.authbus_replay_frontier_sha256,
            provider_effect_rows,
            provider_effect_frontier_sha256,
            provider_invocation_rows,
            provider_invocation_frontier_sha256,
        })
    }
}
