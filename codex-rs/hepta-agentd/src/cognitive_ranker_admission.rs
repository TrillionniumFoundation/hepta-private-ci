//! Live independent admission for the ordinary read-only ranker.
//!
//! Artifact CURRENT authenticates stored bytes, not the evaluator or selector.
//! The host supplies current learning trust, its clock and the actual evaluation
//! owner. A historical receipt cannot stand in for the owner's active ledger.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_intelligence_eval::SelfEvolutionSelectionReceiptV1;
use codex_hepta_intelligence_eval::VerifiedSelfEvolutionRollbackV1;
use codex_hepta_intelligence_eval::VerifiedSelfEvolutionSelectionV1;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;

use crate::CurrentCognitiveRegistry;
use crate::IntuitionPolicyLearningSink;
use crate::PinnedCognitiveRanker;

const MAX_EVALUATION_RECORDS: usize = 4096;

/// One host-owned observation of learning trust and time. `now` uses the same
/// time domain as the independently verified selection and rollback evidence.
pub struct CognitiveAdmissionCurrentV1 {
    pub verifier: Arc<LearningEvidenceVerifierV1>,
    pub now: u64,
}

/// The trusted host must read its current learning authority and clock on every
/// call, including after a trust rotation. A candidate's stored trust snapshot
/// or admission timestamp is not a current observation. Failure closes ranking.
///
/// Called synchronously while the evaluation owner's writer is held; model
/// consumption also holds the ranker cache. Use an independent clock/trust source and
/// must not reenter that owner, the ranker, or artifact publication.
pub trait CurrentCognitiveAdmissionV1: Send + Sync {
    fn current(&self) -> Result<CognitiveAdmissionCurrentV1, String>;
}

/// Host-selected sole evaluation writer and the complete independently frozen
/// dataset. Construction stores the binding; every load and consumption still
/// verifies it against both the selection and the current active ledger.
/// The host must pass its actual evaluation owner, not a historical replica.
pub struct CognitiveRankerEvaluationOwnerV1 {
    learning: Arc<IntuitionPolicyLearningSink>,
    dataset: DatasetSnapshotReceiptV3,
}

impl CognitiveRankerEvaluationOwnerV1 {
    pub fn new(
        learning: Arc<IntuitionPolicyLearningSink>,
        dataset: DatasetSnapshotReceiptV3,
    ) -> Result<Self, String> {
        if dataset.snapshot.source_record_digests.is_empty()
            || dataset.snapshot.source_record_digests.len() > MAX_EVALUATION_RECORDS
        {
            return Err("ranker evaluation dataset exceeds the bounded owner profile".to_string());
        }
        Ok(Self { learning, dataset })
    }

    fn with_current<T>(
        &self,
        receipt: &SelfEvolutionSelectionReceiptV1,
        current: &dyn CurrentCognitiveAdmissionV1,
        consume: impl FnOnce(&LearningEvidenceVerifierV1, u64) -> Result<T, String>,
    ) -> Result<T, String> {
        self.learning
            .with_writer(|writer| {
                // Consumption obtains CURRENT before this lock and retains no
                // artifact-owner guard. This writer stays live through the private,
                // bounded model consumer; no async or publication runs here.
                let observed = current.current()?;
                if observed.verifier.trust_digest() != writer.verifier().trust_digest() {
                    return Err("ranker evaluation owner has different current trust".to_string());
                }
                if self.dataset.snapshot.dataset_digest != receipt.dataset_digest
                    || self.dataset.snapshot.ledger_head_digest != receipt.ledger_head_digest
                    || self.dataset.snapshot.objective_digest != receipt.objective_digest
                {
                    return Err(
                        "ranker evaluation dataset differs from the selected cut".to_string()
                    );
                }
                // Compare the original cut to the selection, not to today's
                // head: unrelated appends must not invalidate live evidence.
                writer
                    .revalidate_dataset_snapshot(&self.dataset, observed.now)
                    .map_err(|error| format!("ranker current evaluation dataset: {error}"))?;
                consume(writer.verifier(), observed.now)
            })
            .map_err(|error| format!("ranker evaluation owner: {error}"))?
    }
}

pub(super) enum CognitiveRankerAdmissionV1 {
    Selection {
        selection: VerifiedSelfEvolutionSelectionV1,
        current: Arc<dyn CurrentCognitiveAdmissionV1>,
        evaluation: Arc<CognitiveRankerEvaluationOwnerV1>,
    },
    Rollback {
        rollback: VerifiedSelfEvolutionRollbackV1,
        current: Arc<dyn CurrentCognitiveAdmissionV1>,
        evaluation: Arc<CognitiveRankerEvaluationOwnerV1>,
    },
    #[cfg(test)]
    Fixture,
}

impl CognitiveRankerAdmissionV1 {
    pub(super) fn revalidate(&self) -> Result<(), String> {
        self.with_current(|| ())
    }

    pub(super) fn with_current<T>(&self, consume: impl FnOnce() -> T) -> Result<T, String> {
        match self {
            Self::Selection {
                selection,
                current,
                evaluation,
            } => evaluation.with_current(selection.receipt(), current.as_ref(), |verifier, now| {
                selection
                    .revalidate_current(verifier, now)
                    .map_err(|error| format!("ranker independent selection: {error}"))?;
                Ok(consume())
            }),
            Self::Rollback {
                rollback,
                current,
                evaluation,
            } => evaluation.with_current(
                rollback.selection().receipt(),
                current.as_ref(),
                |verifier, now| {
                    rollback
                        .revalidate_current(verifier, now)
                        .map_err(|error| format!("ranker independent rollback: {error}"))?;
                    Ok(consume())
                },
            ),
            #[cfg(test)]
            Self::Fixture => Ok(consume()),
        }
    }
}

impl PinnedCognitiveRanker {
    /// Load a candidate only after independent longitudinal evaluation and a
    /// separately authenticated selector have admitted the exact artifact.
    /// Training and held-out evaluation may use different datasets. Selection
    /// binds the canonical model, while decoding independently binds its training
    /// dataset and byte digest. Registry support may bind a V2 manifest closure.
    /// The actual evaluation owner must retain the selected dataset as current.
    #[allow(clippy::too_many_arguments)]
    pub fn load_evaluated(
        owner: AgentId,
        body_generation: u64,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
        selection: &VerifiedSelfEvolutionSelectionV1,
        admission_current: Arc<dyn CurrentCognitiveAdmissionV1>,
        evaluation: Arc<CognitiveRankerEvaluationOwnerV1>,
    ) -> Result<Self, String> {
        let receipt = selection.receipt();
        if body_generation != receipt.candidate_generation.get()
            || selected.manifest.artifact_id != receipt.candidate_id
            || selected.manifest.generation != receipt.candidate_generation
            || model_pin.artifact_digest != receipt.candidate_artifact_digest
            || selected.manifest.objective_digest != receipt.objective_digest
        {
            return Err(
                "selected ranker does not match independently admitted candidate".to_string(),
            );
        }
        Self::load_admitted(
            owner,
            body_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            CognitiveRankerAdmissionV1::Selection {
                selection: selection.clone(),
                current: admission_current,
                evaluation,
            },
        )
    }

    /// Restore the exact independently admitted predecessor in a fresh runtime
    /// generation. Rollback admission, artifact CURRENT and the same evaluation
    /// cut remain live requirements. Withdrawn evaluation requires a new owner
    /// admission; this profile does not promise automatic recovery from it.
    #[allow(clippy::too_many_arguments)]
    pub fn load_evaluated_rollback(
        owner: AgentId,
        body_generation: u64,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        model_pin: TabularPayloadPinV1,
        current: Arc<dyn CurrentCognitiveRegistry>,
        rollback: &VerifiedSelfEvolutionRollbackV1,
        admission_current: Arc<dyn CurrentCognitiveAdmissionV1>,
        evaluation: Arc<CognitiveRankerEvaluationOwnerV1>,
    ) -> Result<Self, String> {
        let receipt = rollback.selection().receipt();
        if body_generation != rollback.rollback_generation().get()
            || selected.manifest.artifact_id != receipt.predecessor_id
            || selected.manifest.generation != receipt.predecessor_generation
            || model_pin.artifact_digest != receipt.predecessor_artifact_digest
            || selected.manifest.objective_digest != receipt.objective_digest
        {
            return Err(
                "rollback ranker does not match independently admitted predecessor".to_string(),
            );
        }
        Self::load_admitted(
            owner,
            body_generation,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            CognitiveRankerAdmissionV1::Rollback {
                rollback: rollback.clone(),
                current: admission_current,
                evaluation,
            },
        )
    }
}
