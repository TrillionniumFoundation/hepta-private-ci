//! Durable, all-children-or-none publication of validated Neuron state migration.
//!
//! Canonical Q24 bytes come from CellStateMigrationV1, created from an
//! acknowledged parent checkpoint and the validated CellSplit contract.
//! Immutable child files are synced and re-read before a single create-only
//! batch commit marker becomes the sole route-visible authority.
//! Independent final-use, live parent journal and original CAS confirmation
//! are mandatory; their real owners are injected, never fabricated here.
//! Interrupted staging has no positive readback and cannot silently resume.

use std::fs;
use std::io::ErrorKind;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_neuron::CellStateBatchReceiptV1;
use codex_hepta_neuron::CellStateCasReceiptV1;
use codex_hepta_neuron::CellStateMigrationPhaseV1;
use codex_hepta_neuron::CellStateMigrationV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::encode_cell_state_v1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use thiserror::Error;

use crate::CellSplitDurableEffectBackendV1;
use crate::CellSplitExecutionIntentV1;
use crate::CellSplitExecutionPlanV1;
use crate::CellSplitExecutionStepV1;
use crate::CellSplitOwnedEffectV1;
use crate::durable::SIDECAR_LOCK_FILE;
use crate::durable::SidecarLock;
use crate::durable::canonical_json;
use crate::durable::lock_sidecar;
use crate::durable::reject_recreated_sidecar_for_owner_history;
use crate::durable::secure_hash_bounded;
use crate::durable::secure_read;
use crate::durable::secure_root;
use crate::durable::sha256;
use crate::durable::write_private_new;

#[path = "cell_split_child_state_cas_backend.rs"]
mod backend;
#[path = "cell_split_child_state_cas_binding.rs"]
mod binding;

use binding::frozen_migration_bytes;

const SCHEMA: &str = "hepta.learning.cell-split.child-state-batch-cas.v1";
const FROZEN: &str = "migration-frozen-plan.json";
const FROZEN_INPUT: &str = "migration-frozen-input.json";
const MAX_CHILD_BYTES: usize = 16 * 1024 * 1024;
const MAX_MANIFEST_BYTES: usize = 64 * 1024;

/// Production adapters must check real signed CAS predecessor state, live
/// acknowledged parent journal frontier, and NDU/Selector final-use authority.
/// A self-asserted digest or a coordinator-side cache is not sufficient.
pub trait CellSplitMigrationAuthorityPortV1 {
    type Error: std::fmt::Display;

    fn current_parent_anchor(
        &mut self,
        plan: &CellSplitExecutionPlanV1,
    ) -> Result<JournalAnchor, Self::Error>;

    fn verify_committed_artifact(
        &mut self,
        plan: &CellSplitExecutionPlanV1,
        cas_receipt_digest: &str,
    ) -> Result<(), Self::Error>;

    fn verify_final_use(
        &mut self,
        plan: &CellSplitExecutionPlanV1,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), Self::Error>;
}

#[derive(Debug, Error)]
pub enum CellSplitChildStateCasErrorV1 {
    #[error("child batch CAS binding, plan, or current state mismatch")]
    Invalid,
    #[error("child migration authority or parent readback denied: {0}")]
    Denied(String),
    #[error("Neuron child migration receipt rejected: {0}")]
    Migration(String),
    #[error("uncommitted child files remain after an ambiguous execution")]
    Ambiguous,
    #[error(transparent)]
    Durable(#[from] crate::AcceptanceError),
    #[error(transparent)]
    Io(#[from] std::io::Error),
    #[error(transparent)]
    Json(#[from] serde_json::Error),
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ChildCasEntryV1 {
    child_id: String,
    state_digest: String,
    payload_digest: String,
    payload_bytes: u64,
    cas_receipt_digest: String,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ChildStateBatchCommitV1 {
    schema: String,
    intent: CellSplitExecutionIntentV1,
    parent_anchor_sequence: u64,
    parent_checkpoint_digest: String,
    split_digest: String,
    fence_digest: String,
    children: Vec<ChildCasEntryV1>,
    commit_witness_digest: String,
    batch_receipt_digest: String,
    migration_receipt_digest: String,
}

/// Single writer of one frozen split. No disk path is built from child IDs:
/// object names only contain derived bounded hashes and numeric ordinals.
pub struct CellSplitChildStateCasOwnerV1<A: CellSplitMigrationAuthorityPortV1> {
    root: PathBuf,
    plan: CellSplitExecutionPlanV1,
    plan_digest: String,
    migration: CellStateMigrationV1,
    frozen_input_bytes: Vec<u8>,
    authority: A,
    _lock: SidecarLock,
}

impl<A: CellSplitMigrationAuthorityPortV1> CellSplitChildStateCasOwnerV1<A> {
    pub fn open(
        root: &Path,
        plan: CellSplitExecutionPlanV1,
        migration: CellStateMigrationV1,
        authority: A,
    ) -> Result<Self, CellSplitChildStateCasErrorV1> {
        // Require the coordinator's complete frozen-plan contract even when
        // this effect owner is opened independently of Agentd.
        let plan_digest = plan
            .digest()
            .map_err(|_| CellSplitChildStateCasErrorV1::Invalid)?;
        if migration.phase() != CellStateMigrationPhaseV1::Prepared
            || migration.operation_id().as_str() != plan.split_id
            || migration.parent_anchor().sequence == 0
            || migration.parent_anchor().sequence == u64::MAX
            || migration.parent_anchor().checkpoint_digest.is_zero()
            || migration.split_digest().is_zero()
            || migration.fence_digest().is_zero()
            || !(2..=64).contains(&migration.children().len())
            || plan.parent_generation == 0
            || plan.parent_generation.checked_add(1) != Some(plan.child_generation)
            || plan.owner_ids[1].is_empty()
        {
            return Err(CellSplitChildStateCasErrorV1::Invalid);
        }
        for child in migration.children() {
            if child.parent_generation.get() != plan.parent_generation
                || child.candidate_generation.get() != plan.child_generation
                || child.parent_scope.to_string() != plan.scope_digest
                || child.parent_checkpoint_digest != migration.parent_anchor().checkpoint_digest
                || !child.verify_digest()
            {
                return Err(CellSplitChildStateCasErrorV1::Invalid);
            }
            let length = encode_cell_state_v1(child).len();
            if length == 0 || length > MAX_CHILD_BYTES {
                return Err(CellSplitChildStateCasErrorV1::Invalid);
            }
        }
        let root = secure_root(root, "child migration CAS root")?;
        // Once an owner lock has existed, the two frozen manifests cannot be
        // recreated after deletion. A lost manifest may conceal an already
        // staged or published child batch: only external reconciliation may
        // recover it, never implicit reinitialization from caller inputs.
        let initialized_before = match fs::symlink_metadata(root.join(SIDECAR_LOCK_FILE)) {
            Ok(_) => true,
            Err(error) if error.kind() == ErrorKind::NotFound => false,
            Err(error) => return Err(error.into()),
        };
        reject_recreated_sidecar_for_owner_history(
            &root,
            initialized_before,
            &[FROZEN, FROZEN_INPUT],
            &["migration-", "child-"],
        )?;
        let lock = lock_sidecar(&root)?;
        reject_recreated_sidecar_for_owner_history(
            &root,
            initialized_before,
            &[FROZEN, FROZEN_INPUT],
            &["migration-", "child-"],
        )?;

        let frozen_path = root.join(FROZEN);
        let frozen_bytes = canonical_json(&plan)?;
        let frozen_input_bytes = frozen_migration_bytes(&migration, &plan_digest)?;
        match fs::symlink_metadata(&frozen_path) {
            Ok(_) if secure_read(&frozen_path, MAX_MANIFEST_BYTES)? != frozen_bytes => {
                return Err(CellSplitChildStateCasErrorV1::Invalid);
            }
            Ok(_) => {}
            Err(error) if error.kind() == ErrorKind::NotFound => {
                if initialized_before {
                    return Err(CellSplitChildStateCasErrorV1::Ambiguous);
                }
                write_private_new(&frozen_path, &frozen_bytes)?;
            }
            Err(error) => return Err(error.into()),
        }
        let input_path = root.join(FROZEN_INPUT);
        match fs::symlink_metadata(&input_path) {
            Ok(_) if secure_read(&input_path, MAX_MANIFEST_BYTES)? != frozen_input_bytes => {
                return Err(CellSplitChildStateCasErrorV1::Invalid);
            }
            Ok(_) => {}
            Err(error) if error.kind() == ErrorKind::NotFound => {
                if initialized_before {
                    return Err(CellSplitChildStateCasErrorV1::Ambiguous);
                }
                write_private_new(&input_path, &frozen_input_bytes)?;
            }
            Err(error) => return Err(error.into()),
        }
        Ok(Self {
            root,
            plan,
            plan_digest,
            migration,
            frozen_input_bytes,
            authority,
            _lock: lock,
        })
    }
}

#[cfg(test)]
#[path = "cell_split_child_state_cas_tests.rs"]
mod tests;
