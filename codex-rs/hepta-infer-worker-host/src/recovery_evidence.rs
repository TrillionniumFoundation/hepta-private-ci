//! Persist complete signed recovery evidence before entering the existing actor.
//!
//! This adapter authenticates the original execution identity and the fresh
//! recovery evidence with the current verifier. Archive failure is returned
//! before queue admission. Queue acceptance, final-use validation and uncertain
//! replies retain the existing actor semantics.

use std::error::Error as StdError;
use std::fmt;
use std::fs::File;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_infer_core::control_contracts::SignedExecutionAuthorityBundle;
use codex_hepta_infer_core::control_contracts::TrustKey;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_infer_core::recovery_contracts::RecoveryContractError;
use codex_hepta_infer_core::recovery_contracts::SignedRecoveryIndeterminateRetirement;
use codex_hepta_infer_core::recovery_contracts::SignedRecoveryReconciliationReceipt;
use codex_hepta_infer_core::recovery_contracts::verify_execution_plan_for_recovery;
use codex_hepta_infer_core::recovery_contracts::verify_recovery_reconciliation_receipt;
use codex_hepta_infer_core::recovery_contracts::verify_recovery_retirement;
use serde::Serialize;

use crate::NativeControlActorError;
use crate::NativeReconcilerActor;

#[cfg(unix)]
#[path = "recovery_evidence_storage.rs"]
mod storage;

#[derive(Debug)]
pub enum RecoveryEvidenceError {
    UnsupportedPlatform,
    InvalidDirectory,
    InvalidEvidence,
    EvidenceConflict,
    EvidenceTooLarge,
    Contract(RecoveryContractError),
    Actor(NativeControlActorError),
    Encoding(serde_json::Error),
    Io(std::io::Error),
}

impl fmt::Display for RecoveryEvidenceError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for RecoveryEvidenceError {}

impl From<RecoveryContractError> for RecoveryEvidenceError {
    fn from(error: RecoveryContractError) -> Self {
        Self::Contract(error)
    }
}

impl From<NativeControlActorError> for RecoveryEvidenceError {
    fn from(error: NativeControlActorError) -> Self {
        Self::Actor(error)
    }
}

impl From<serde_json::Error> for RecoveryEvidenceError {
    fn from(error: serde_json::Error) -> Self {
        Self::Encoding(error)
    }
}

impl From<std::io::Error> for RecoveryEvidenceError {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error)
    }
}

/// Owner-private archive for the actual recovery CLI and actor adapter.
///
/// A file is create-only, bounded and synchronized together with its directory.
/// An existing file must contain the exact complete signed evidence. A failed
/// write is retained for inspection; it is never replaced or treated as proof.
pub struct RecoveryEvidenceStore {
    #[cfg(unix)]
    directory: storage::EvidenceDirectory,
}

#[derive(Serialize)]
struct ArchiveRecord<'a, T: Serialize> {
    schema: &'static str,
    kind: &'static str,
    execution_authority: &'a SignedExecutionAuthorityBundle,
    evidence: &'a T,
    evidence_digest: &'a str,
    authenticated_key_ids: &'a [String],
}

impl RecoveryEvidenceStore {
    pub fn open(path: &Path) -> Result<Self, RecoveryEvidenceError> {
        #[cfg(unix)]
        {
            Ok(Self {
                directory: storage::EvidenceDirectory::open(path)?,
            })
        }
        #[cfg(not(unix))]
        {
            let _ = path;
            Err(RecoveryEvidenceError::UnsupportedPlatform)
        }
    }

    pub async fn reconcile(
        &self,
        reconciler: &NativeReconcilerActor,
        now_unix_ms: u64,
        trust_keys: &[TrustKey],
        signed_bundle: &SignedExecutionAuthorityBundle,
        signed: &SignedRecoveryReconciliationReceipt,
    ) -> Result<NativeRunRecord, RecoveryEvidenceError> {
        let plan = Arc::new(verify_execution_plan_for_recovery(
            trust_keys,
            signed_bundle,
        )?);
        let verified = Arc::new(verify_recovery_reconciliation_receipt(
            now_unix_ms,
            trust_keys,
            &plan,
            signed,
        )?);
        let authenticated_key_ids = [verified.authenticated_key_id().to_string()];
        let bytes = serde_json::to_vec(&ArchiveRecord {
            schema: "hepta.inference-control.signed-recovery-archive.v1",
            kind: "reconciliation",
            execution_authority: signed_bundle,
            evidence: signed,
            evidence_digest: verified.receipt_digest(),
            authenticated_key_ids: &authenticated_key_ids,
        })?;
        let name = format!("reconciliation-{}.json", verified.receipt_digest());
        let _evidence = self.persist(&name, &bytes)?;
        Ok(reconciler
            .reconcile(plan.request_id().to_string(), plan, verified)
            .await?)
    }

    pub async fn retire(
        &self,
        reconciler: &NativeReconcilerActor,
        now_unix_ms: u64,
        trust_keys: &[TrustKey],
        signed_bundle: &SignedExecutionAuthorityBundle,
        signed: &SignedRecoveryIndeterminateRetirement,
    ) -> Result<NativeRunRecord, RecoveryEvidenceError> {
        let plan = Arc::new(verify_execution_plan_for_recovery(
            trust_keys,
            signed_bundle,
        )?);
        let verified = Arc::new(verify_recovery_retirement(
            now_unix_ms,
            trust_keys,
            &plan,
            signed,
        )?);
        let bytes = serde_json::to_vec(&ArchiveRecord {
            schema: "hepta.inference-control.signed-recovery-archive.v1",
            kind: "retirement",
            execution_authority: signed_bundle,
            evidence: signed,
            evidence_digest: verified.retirement_digest(),
            authenticated_key_ids: verified.key_ids(),
        })?;
        let name = format!("retirement-{}.json", verified.retirement_digest());
        let _evidence = self.persist(&name, &bytes)?;
        Ok(reconciler
            .retire(plan.request_id().to_string(), plan, verified)
            .await?)
    }

    fn persist(&self, name: &str, bytes: &[u8]) -> Result<File, RecoveryEvidenceError> {
        #[cfg(unix)]
        {
            self.directory.persist(name, bytes)
        }
        #[cfg(not(unix))]
        {
            let _ = (name, bytes);
            Err(RecoveryEvidenceError::UnsupportedPlatform)
        }
    }
}

#[cfg(all(test, unix))]
#[path = "recovery_evidence_tests.rs"]
mod tests;
