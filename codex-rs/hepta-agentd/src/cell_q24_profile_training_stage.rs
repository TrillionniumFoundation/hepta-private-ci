//! Source-aware compatibility lane for the signed multi-episode profile.
//! The profile carries HQ24T001 material, not a captured HQ24T002 capability.
//! These methods reuse the existing Stage's owners and non-queuing lane. They
//! do not implement the sealed Reader trait or enroll a Root/Model factory.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;

use codex_hepta_intelligence_eval::ProductEvaluationExecutionStoreErrorV1;
use codex_hepta_learning_artifacts::LearningIterationReceiptV1;
use codex_hepta_learning_artifacts::LearningIterationSnapshotV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_neuron::AnchorWitnessStore;

use super::OriginalCellQ24TrainingCompletionV1;
use super::OriginalCellQ24TrainingReceiptErrorV1;
use super::OriginalCellQ24TrainingReceiptOwnerV1;
use super::OriginalCellQ24TrainingStageErrorV1;
use super::OriginalCellQ24TrainingStageV1;
use super::Owners;
use crate::AgentdIdentity;
use crate::CellQ24TrainingOutcomeV1;
use crate::CellQ24TrainingOwnerErrorV1;
use crate::CellQ24TrainingOwnerV1;
use crate::CircuitTaskSourceReadbackV1;
use crate::ProfiledCellQ24DatasetErrorV1;
use crate::ProfiledCellQ24DatasetV1;
use crate::cell_composed_q24::OriginalQ24OwnerReadV1;
use crate::learning_owner_journal::LearningOriginalOwnerErrorV1;

/// Source rejection remains distinct from an occupied, uncertain or failed
/// original Stage. Neither category proves that a native fit did not happen.
#[derive(Debug, thiserror::Error)]
pub enum ProfiledCellQ24TrainingStageErrorV1 {
    #[error("profiled Dataset source: {0}")]
    Source(#[from] ProfiledCellQ24DatasetErrorV1),
    #[error("original training stage: {0}")]
    Stage(#[from] OriginalCellQ24TrainingStageErrorV1),
}

type Error = ProfiledCellQ24TrainingStageErrorV1;

impl From<CellQ24TrainingOwnerErrorV1> for Error {
    fn from(error: CellQ24TrainingOwnerErrorV1) -> Self {
        Self::Stage(error.into())
    }
}

/// The host transfers the sealed profile and its original read owners. No
/// descriptor, key, witness, role or current captured Source is manufactured.
pub struct ProfiledCellQ24TrainingSourceV1<W: AnchorWitnessStore> {
    pub material: Arc<ProfiledCellQ24DatasetV1>,
    pub ledger: Arc<Mutex<LedgerWriter>>,
    pub source: Arc<CircuitTaskSourceReadbackV1<W>>,
    pub identity: AgentdIdentity,
}

impl<W: AnchorWitnessStore> Clone for ProfiledCellQ24TrainingSourceV1<W> {
    fn clone(&self) -> Self {
        Self {
            material: Arc::clone(&self.material),
            ledger: Arc::clone(&self.ledger),
            source: Arc::clone(&self.source),
            identity: self.identity.clone(),
        }
    }
}

impl<W: AnchorWitnessStore> ProfiledCellQ24TrainingSourceV1<W> {
    fn require_current(&self, dataset: &LearningIterationSnapshotV1) -> Result<(), Error> {
        let profile = self.material.profile();
        let request = &dataset.request;
        if profile.principal_id != request.principal_id
            || profile.agent_id.as_str() != request.agent_id.as_str()
            || profile.cell_id != request.cell_id
            || profile.objective_digest != request.envelope.objective_digest
            || profile.selected_bundle
                != request.selected_bundle.digest().map_err(|_| {
                    OriginalCellQ24TrainingStageErrorV1::Binding("original selected bundle")
                })?
        {
            return Err(OriginalCellQ24TrainingStageErrorV1::Binding(
                "original Dataset and training request",
            )
            .into());
        }
        self.material
            .require_request_source(&request.source_run_id, request.completed_task_receipt)?;
        let mut ledger = self
            .ledger
            .try_lock()
            .map_err(|_| OriginalCellQ24TrainingStageErrorV1::CommitUncertain)?;
        // The compatibility material's logical snapshot is not physical CURRENT.
        // Use the same held durable Ledger and independent witness on both sides
        // of the complete profile/source read. Segmented custody is rejected by
        // the existing concrete API until it has an equivalent CURRENT protocol.
        let before = ledger
            .read_current_durable_snapshot()
            .map_err(ProfiledCellQ24DatasetErrorV1::from)?;
        self.material
            .revalidate(&ledger, &self.source, &self.identity)?;
        let after = ledger
            .read_current_durable_snapshot()
            .map_err(ProfiledCellQ24DatasetErrorV1::from)?;
        if before.head_digest != after.head_digest
            || before.records().len() != after.records().len()
        {
            return Err(ProfiledCellQ24DatasetErrorV1::Binding(
                "original durable ledger changed across source read",
            )
            .into());
        }
        Ok(())
    }
}

enum ProfiledTrainingPreparation {
    Completed(Box<OriginalCellQ24TrainingCompletionV1>),
    Unattested {
        outcome: CellQ24TrainingOutcomeV1,
        checked_at: u64,
    },
}

impl<TW: AnchorWitnessStore + Send + 'static, RW: AnchorWitnessStore + Send + 'static>
    OriginalCellQ24TrainingStageV1<TW, RW>
{
    /// Fit only the exact source-derived legacy batch. A withdrawal observed
    /// after fit withholds the Generator signature; the actual native result
    /// remains retained under the original job and is never retrained.
    pub async fn execute_training_from_original_dataset<W: AnchorWitnessStore + Send + 'static>(
        &self,
        dataset: &LearningIterationSnapshotV1,
        source: ProfiledCellQ24TrainingSourceV1<W>,
        cancellation: Arc<AtomicBool>,
    ) -> Result<OriginalCellQ24TrainingCompletionV1, Error> {
        self.require_dataset(dataset)?;
        let operation_started_at = super::super::now()
            .map_err(OriginalCellQ24TrainingReceiptErrorV1::from)
            .map_err(OriginalCellQ24TrainingStageErrorV1::from)?;
        // Keep the common lane finalization even when the profile refuses.
        // Existing captured-Source tail and cancellation checks remain conditional
        // on that owner's actual capture; this legacy profile creates no proof.
        let (completed, new_work_started_at) = self
            .in_lane(move |owners, _source| {
                Ok(owners.execute_profiled_training(&source, &cancellation, operation_started_at))
            })
            .await??;
        if let Some(started_at) = new_work_started_at {
            let fresh_now = super::super::now()
                .map_err(|_| OriginalCellQ24TrainingStageErrorV1::CommitUncertain)?;
            if fresh_now < started_at || fresh_now >= dataset.request.envelope.expiry_unix_seconds {
                return Err(OriginalCellQ24TrainingStageErrorV1::CommitUncertain.into());
            }
        }
        Ok(completed)
    }

    /// Read only the original completed native result and retained signature.
    /// Missing or Pending cannot fit, claim, sign, or renew evidence.
    pub async fn readback_from_original_dataset<W: AnchorWitnessStore + Send + 'static>(
        &self,
        dataset: &LearningIterationSnapshotV1,
        source: ProfiledCellQ24TrainingSourceV1<W>,
    ) -> Result<OriginalCellQ24TrainingCompletionV1, Error> {
        self.require_dataset(dataset)?;
        self.in_lane(move |owners, _source| Ok(owners.read_profiled_completion(&source)))
            .await?
    }

    pub async fn receipt_attestation_from_original_dataset<
        W: AnchorWitnessStore + Send + 'static,
    >(
        &self,
        dataset: &LearningIterationSnapshotV1,
        source: ProfiledCellQ24TrainingSourceV1<W>,
        expected: &LearningIterationReceiptV1,
    ) -> Result<SignedLearningEvidenceV1, Error> {
        let completed = self.readback_from_original_dataset(dataset, source).await?;
        if &completed.receipt != expected {
            return Err(OriginalCellQ24TrainingStageErrorV1::Binding(
                "exact original Training receipt",
            )
            .into());
        }
        Ok(completed.attestation)
    }
}

impl<TW: AnchorWitnessStore, RW: AnchorWitnessStore> Owners<TW, RW> {
    fn execute_profiled_training<SW: AnchorWitnessStore>(
        &mut self,
        source: &ProfiledCellQ24TrainingSourceV1<SW>,
        cancellation: &AtomicBool,
        operation_started_at: u64,
    ) -> Result<(OriginalCellQ24TrainingCompletionV1, Option<u64>), Error> {
        source.require_current(&self.receipts.config.dataset)?;
        let batch = source.material.batch();
        self.training.require_profiled_batch(batch)?;
        let prepared = self.prepare_profiled_training(cancellation, operation_started_at)?;
        // A completed native fit is not permission to sign withdrawn material.
        source.require_current(&self.receipts.config.dataset)?;
        let (_completed, new_work_started_at) =
            self.complete_profiled_training(prepared, operation_started_at)?;
        source.require_current(&self.receipts.config.dataset)?;
        // Source I/O can block. Re-read the actual native/signature journals and
        // retained signature window after it without claiming Missing or Pending.
        let completed = self.read_original_completion()?;
        Ok((completed, new_work_started_at))
    }

    fn read_profiled_completion<SW: AnchorWitnessStore>(
        &mut self,
        source: &ProfiledCellQ24TrainingSourceV1<SW>,
    ) -> Result<OriginalCellQ24TrainingCompletionV1, Error> {
        source.require_current(&self.receipts.config.dataset)?;
        let batch = source.material.batch();
        self.training.require_profiled_batch(batch)?;
        self.read_original_completion()?;
        source.require_current(&self.receipts.config.dataset)?;
        Ok(self.read_original_completion()?)
    }

    fn prepare_profiled_training(
        &mut self,
        cancellation: &AtomicBool,
        operation_started_at: u64,
    ) -> Result<ProfiledTrainingPreparation, OriginalCellQ24TrainingStageErrorV1> {
        match self.receipts.journal.read(&self.receipts.saved) {
            Ok(_) => self
                .read_original_completion()
                .map(Box::new)
                .map(ProfiledTrainingPreparation::Completed),
            Err(LearningOriginalOwnerErrorV1::Store(
                ProductEvaluationExecutionStoreErrorV1::Missing,
            )) => {
                let training: &mut CellQ24TrainingOwnerV1<TW> = &mut self.training;
                let receipts: &mut OriginalCellQ24TrainingReceiptOwnerV1<RW> = &mut self.receipts;
                let retained_outcome = match CellQ24TrainingOwnerV1::readback_with_source(
                    training,
                    &OriginalQ24OwnerReadV1,
                ) {
                    Ok(outcome) => Some(outcome),
                    Err(CellQ24TrainingOwnerErrorV1::Store(
                        ProductEvaluationExecutionStoreErrorV1::Missing,
                    )) => None,
                    Err(error) => return Err(error.into()),
                };
                let now =
                    super::super::now().map_err(OriginalCellQ24TrainingReceiptErrorV1::from)?;
                receipts
                    .config
                    .verifier
                    .require_signer_binding(
                        LearningEvidenceRoleV1::Generator,
                        &receipts.config.signer,
                        now,
                    )
                    .map_err(OriginalCellQ24TrainingReceiptErrorV1::from)?;
                if now >= receipts.config.dataset.request.envelope.expiry_unix_seconds
                    || now < operation_started_at
                {
                    return Err(OriginalCellQ24TrainingStageErrorV1::DeadlineExceeded);
                }
                let outcome = match retained_outcome {
                    Some(outcome) => outcome,
                    None => training
                        .fit_or_readback_with_source(cancellation, &OriginalQ24OwnerReadV1)?,
                };
                #[cfg(target_os = "linux")]
                training.require_live_source_if_captured()?;
                Ok(ProfiledTrainingPreparation::Unattested {
                    outcome,
                    checked_at: now,
                })
            }
            Err(error) => Err(OriginalCellQ24TrainingReceiptErrorV1::from(error).into()),
        }
    }

    fn complete_profiled_training(
        &mut self,
        prepared: ProfiledTrainingPreparation,
        operation_started_at: u64,
    ) -> Result<
        (OriginalCellQ24TrainingCompletionV1, Option<u64>),
        OriginalCellQ24TrainingStageErrorV1,
    > {
        match prepared {
            ProfiledTrainingPreparation::Completed(completed) => Ok((*completed, None)),
            ProfiledTrainingPreparation::Unattested {
                outcome,
                checked_at,
            } => {
                let fresh_now =
                    super::super::now().map_err(OriginalCellQ24TrainingReceiptErrorV1::from)?;
                if fresh_now < checked_at
                    || fresh_now
                        >= self
                            .receipts
                            .config
                            .dataset
                            .request
                            .envelope
                            .expiry_unix_seconds
                {
                    return Err(OriginalCellQ24TrainingStageErrorV1::DeadlineExceeded);
                }
                let (receipt, attestation) = self
                    .receipts
                    .attest_completion_with_source(&mut self.training, &OriginalQ24OwnerReadV1)?;
                Ok((
                    OriginalCellQ24TrainingCompletionV1 {
                        outcome,
                        receipt,
                        attestation,
                    },
                    Some(operation_started_at),
                ))
            }
        }
    }
}
