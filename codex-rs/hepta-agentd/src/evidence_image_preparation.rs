//! Explicit, offline preparation of the existing Evidence database lineage.
//!
//! This maintenance operation never signs a recovery frontier or admits a daemon.
//! The stopped registered owner and its original writer lock remain live until
//! the same database pool has closed and the final Registry read has succeeded.

use std::fs::File;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_evidence::EVIDENCE_DATABASE_LINEAGE;
use codex_hepta_evidence::EvidenceRecoverySnapshotV3;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_paths::HeptaFleetRoot;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use serde::Deserialize;
use serde::Serialize;

use crate::AgentdError;
use crate::evidence_frontier_v4::EvidenceRecoveryOpenError;

#[path = "evidence_image_preparation_owner.rs"]
mod owner;

/// Initialization refuses any existing database. Migration requires one.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum EvidenceRecoveryImageMode {
    Initialize,
    Migrate,
}

/// Unsigned image facts for an independently held recovery authority.
/// This value cannot be supplied in place of an authenticated V4 frontier.
#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreparedEvidenceRecoveryImage {
    pub schema_version: u32,
    pub agent_id: AgentId,
    pub registry_generation: u64,
    pub mode: EvidenceRecoveryImageMode,
    pub bound_store_id: Option<String>,
    pub snapshot: EvidenceRecoverySnapshotV3,
}

/// Prepare a new or older image while its actual registered Agent is stopped.
///
/// The caller must stop the owning supervisor's admission before maintenance.
/// A concurrent lifecycle change is rejected; the original retained writer lock
/// prevents another cooperating daemon from entering the database meanwhile.
/// Current migrations validate every retained checksum before installing only
/// missing migrations. The result is unsigned, and ordinary startup still needs
/// a separately approved V4 checkpoint from outside the rollback domain.
pub async fn prepare_evidence_recovery_image(
    fleet_root: &Path,
    agent_id: &AgentId,
    expected_generation: u64,
    mode: EvidenceRecoveryImageMode,
) -> Result<PreparedEvidenceRecoveryImage, AgentdError> {
    let owner = EvidenceImagePreparationOwner::open(fleet_root, agent_id, expected_generation)?;
    let path = owner
        .record
        .layout
        .home_root()
        .join(EVIDENCE_DATABASE_LINEAGE);
    let exists = match std::fs::symlink_metadata(&path) {
        Ok(metadata) if metadata.is_file() && !metadata.file_type().is_symlink() => true,
        Ok(_) => return Err(invalid("evidence image must be a physical regular file")),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => false,
        Err(error) => return Err(error.into()),
    };
    if matches!(mode, EvidenceRecoveryImageMode::Initialize) == exists {
        return Err(invalid(match mode {
            EvidenceRecoveryImageMode::Initialize => {
                "initialization refuses an existing evidence image"
            }
            EvidenceRecoveryImageMode::Migrate => "migration requires an existing evidence image",
        }));
    }
    owner.require_current()?;
    let sqlite = SqliteConfig::from_sqlite_home(AbsolutePathBuf::from_absolute_path(
        owner.record.layout.home_root(),
    )?);
    let runtime = tokio::runtime::Handle::try_current()
        .map_err(|error| invalid(&format!("maintenance owner requires the runtime: {error}")))?;
    let agent_id = agent_id.clone();
    let owner = Arc::new(owner);
    let mut retained = PreparationUntilClosed {
        owner: Some(Arc::clone(&owner)),
    };
    let task = runtime.spawn(async move {
        let outcome = async {
            if mode == EvidenceRecoveryImageMode::Migrate {
                // An existing empty/unidentified SQLite image is not an old Evidence
                // lineage. This read-only check cannot turn migration into bootstrap.
                let pool = sqlite.open_read_only_pool(&path).await.map_err(|error| {
                    EvidenceRecoveryOpenError::Unconfirmed(invalid(&error.to_string()))
                })?;
                let recorded = sqlx::query_scalar::<_, i64>(
                    "SELECT COUNT(*) FROM _sqlx_migrations WHERE success = 1",
                )
                .fetch_one(&pool)
                .await
                .map_err(|error| invalid(&error.to_string()));
                pool.close().await;
                owner
                    .require_current()
                    .map_err(EvidenceRecoveryOpenError::Closed)?;
                if recorded.map_err(EvidenceRecoveryOpenError::Closed)? == 0 {
                    return Err(EvidenceRecoveryOpenError::Closed(invalid(
                        "migration requires a retained applied Evidence ledger",
                    )));
                }
            }
            // The existing owner-controlled pool and historical migration checks own
            // all creation/migration. No SQLx ledger or historical checksum is edited.
            let store = HeptaEvidenceStore::open(&sqlite).await.map_err(|error| {
                EvidenceRecoveryOpenError::Unconfirmed(invalid(&error.to_string()))
            })?;
            let result = async {
                owner.require_current()?;
                let bound_store_id = store
                    .recovery_store_id()
                    .await
                    .map_err(|error| invalid(&error.to_string()))?;
                let snapshot = store
                    .recovery_snapshot_v3()
                    .await
                    .map_err(|error| invalid(&error.to_string()))?;
                owner.require_current()?;
                Ok(PreparedEvidenceRecoveryImage {
                    schema_version: 1,
                    agent_id,
                    registry_generation: expected_generation,
                    mode,
                    bound_store_id,
                    snapshot,
                })
            }
            .await;
            store.close().await;
            let current = owner.require_current();
            match (result, current) {
                (Err(error), _) | (_, Err(error)) => Err(EvidenceRecoveryOpenError::Closed(error)),
                (Ok(prepared), Ok(())) => Ok(prepared),
            }
        }
        .await;
        let result = match outcome {
            Ok(prepared) => Ok(prepared),
            Err(EvidenceRecoveryOpenError::Closed(error)) => Err(error),
            Err(EvidenceRecoveryOpenError::Unconfirmed(error)) => return Err(error),
        };
        // All opened handles completed close before the original owner's Drop
        // can unlock its writer. The final Registry/error ordering stays intact.
        drop(retained.owner.take());
        result
    });
    // Dropping this wait detaches the task. It neither cancels maintenance nor
    // unlocks its original owner before the actual pools have finished closing.
    task.await.map_err(|error| {
        invalid(&format!(
            "maintenance cleanup stopped; original owner remains fenced: {error}"
        ))
    })?
}

// Runtime teardown or a handleless open error cannot prove a clean handoff.
// Retain this exact owner's writer, home and run handles until process exit.
struct PreparationUntilClosed {
    owner: Option<Arc<EvidenceImagePreparationOwner>>,
}

impl Drop for PreparationUntilClosed {
    fn drop(&mut self) {
        if let Some(owner) = self.owner.take() {
            std::mem::forget(owner);
        }
    }
}

struct EvidenceImagePreparationOwner {
    registry: FleetRegistry,
    record: AgentRecord,
    home: File,
    run: File,
    writer: File,
}

impl EvidenceImagePreparationOwner {
    fn open(
        fleet_root: &Path,
        agent_id: &AgentId,
        expected_generation: u64,
    ) -> Result<Self, AgentdError> {
        if fleet_root.canonicalize()? != fleet_root {
            return Err(invalid("fleet root must have its exact canonical spelling"));
        }
        let fleet = HeptaFleetRoot::parse(fleet_root.to_owned())
            .map_err(|error| invalid(&error.to_string()))?;
        let registry = FleetRegistry::open_existing(fleet)?;
        let record = registry.load_agent(agent_id)?;
        if record.lifecycle.lifecycle != AgentLifecycle::Stopped
            || record.lifecycle.generation != expected_generation
        {
            return Err(invalid(
                "preparation requires the exact stopped Registry generation",
            ));
        }
        let home = owner::open_directory(record.layout.home_root())?;
        let run = owner::open_directory(record.layout.run_root())?;
        let writer = owner::open_writer(&run, record.layout.writer_lock())?;
        writer.try_lock().map_err(|error| {
            invalid(&format!(
                "original Agent writer is busy or unavailable: {error}"
            ))
        })?;
        let owner = Self {
            registry,
            record,
            home,
            run,
            writer,
        };
        owner.require_current()?;
        Ok(owner)
    }

    fn require_current(&self) -> Result<(), AgentdError> {
        owner::require_directory(&self.home, self.record.layout.home_root())?;
        owner::require_directory(&self.run, self.record.layout.run_root())?;
        owner::require_writer(&self.run, &self.writer, self.record.layout.writer_lock())?;
        if self.registry.load_agent(&self.record.manifest.agent_id)? != self.record {
            return Err(invalid(
                "Registry identity or lifecycle changed during preparation",
            ));
        }
        Ok(())
    }
}

impl Drop for EvidenceImagePreparationOwner {
    fn drop(&mut self) {
        let _ = self.writer.unlock();
    }
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(format!(
        "kernel.evidence explicit image preparation: {message}"
    ))
}

#[cfg(all(test, unix))]
#[path = "evidence_image_preparation_tests.rs"]
mod tests;

#[cfg(all(test, any(unix, windows)))]
use crate as recovery_api;
#[cfg(all(test, any(unix, windows)))]
#[path = "../tests/support/recovery.rs"]
pub(crate) mod recovery_test_support;
