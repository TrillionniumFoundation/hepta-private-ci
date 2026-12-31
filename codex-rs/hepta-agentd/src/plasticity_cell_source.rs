//! Live typed Cell action source for the existing governed proposal resolver.
//! This route preserves the legacy SparseJournal source and never treats a
//! Temporal/ProgramCell state projection as a Sparse eligibility trace.

use super::*;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellHistoricalCheckpointQueryV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::CellPlasticityActionV1;

type CellActionReader =
    Box<dyn Fn() -> Result<CellPlasticityActionV1, PlasticityOwnerEvidenceErrorV1> + Send>;

#[cfg(test)]
#[path = "plasticity_cell_source_tests.rs"]
mod tests;

pub(super) enum DynamicEligibilityOwnerV1 {
    Legacy {
        journal: Arc<Mutex<SparseJournal>>,
        anchor: JournalAnchor,
    },
    Cell {
        original: CellPlasticityActionV1,
        read: CellActionReader,
    },
}

impl DynamicEligibilityOwnerV1 {
    pub(super) fn legacy(
        journal: Arc<Mutex<SparseJournal>>,
        anchor: JournalAnchor,
    ) -> Result<Self, PlasticityOwnerEvidenceErrorV1> {
        if anchor.sequence == 0 || anchor.checkpoint_digest.is_zero() {
            return Err(PlasticityOwnerEvidenceErrorV1::InvalidReceipt);
        }
        {
            let owner = journal
                .lock()
                .map_err(|_| PlasticityOwnerEvidenceErrorV1::Unavailable)?;
            let checkpoint = owner
                .current()
                .map_err(|_| PlasticityOwnerEvidenceErrorV1::Unavailable)?
                .ok_or(PlasticityOwnerEvidenceErrorV1::Missing)?;
            if checkpoint.digest() != anchor.checkpoint_digest {
                return Err(PlasticityOwnerEvidenceErrorV1::ContextMismatch);
            }
        }
        Ok(Self::Legacy { journal, anchor })
    }

    pub(super) fn current(
        &self,
    ) -> Result<(Digest32, Digest32, Vec<i64>), PlasticityOwnerEvidenceErrorV1> {
        match self {
            Self::Legacy { journal, anchor } => {
                let owner = journal
                    .lock()
                    .map_err(|_| PlasticityOwnerEvidenceErrorV1::Unavailable)?;
                let checkpoint = owner
                    .current()
                    .map_err(|_| PlasticityOwnerEvidenceErrorV1::Unavailable)?
                    .ok_or(PlasticityOwnerEvidenceErrorV1::Missing)?;
                if checkpoint.digest().is_zero()
                    || !owner
                        .contains_anchor(*anchor)
                        .map_err(|_| PlasticityOwnerEvidenceErrorV1::Unavailable)?
                {
                    return Err(PlasticityOwnerEvidenceErrorV1::ContextMismatch);
                }
                Ok((
                    plasticity_eligibility_digest_v1(checkpoint)?,
                    checkpoint.digest(),
                    checkpoint.eligibility_q24().to_vec(),
                ))
            }
            Self::Cell { original, read } => {
                let current = read()?;
                if current.action_subject_digest() != original.action_subject_digest()
                    || current.eligibility_digest() != original.eligibility_digest()
                    || current.eligibility() != original.eligibility()
                    || current.objective_digest() != original.objective_digest()
                    || current.weights_digest() != original.weights_digest()
                    || current.generation() != original.generation()
                {
                    return Err(PlasticityOwnerEvidenceErrorV1::ContextMismatch);
                }
                Ok((
                    current.eligibility_digest(),
                    current.observed_current_head().checkpoint_digest,
                    current.eligibility().eligibility_q24().to_vec(),
                ))
            }
        }
    }

    pub(super) fn require_context(
        &self,
        query: &PlasticityOwnerEvidenceQueryV1,
    ) -> Result<(), PlasticityOwnerEvidenceErrorV1> {
        if let Self::Cell { original, .. } = self
            && (query.objective_digest != original.objective_digest()
                || query.selected_artifact_digest != original.weights_digest()
                || query.baseline_generation != original.generation())
        {
            return Err(PlasticityOwnerEvidenceErrorV1::ContextMismatch);
        }
        Ok(())
    }
}

impl PlasticityDynamicOwnerEvidenceResolverV1 {
    /// Bind an exact historical action through its live original typed owner.
    /// The host selects this route explicitly with `cell_history`; the process
    /// descriptor also supports the mutually exclusive legacy `neuron` source.
    ///
    /// NDU must already retain a projection for the returned action subject;
    /// the caller cannot substitute the latest shared head for that subject.
    /// The artifact being edited must be the action's effective composed weights
    /// at the same generation. All existing NDU/policy/independent-evaluation
    /// checks still apply. This constructor creates no proposal or adoption.
    #[allow(clippy::too_many_arguments)]
    pub fn new_with_cell_history<W, K>(
        ndu_owner_id: StableId,
        cell_owner_id: StableId,
        ndu_journal: Arc<RwLock<NduProjectionJournalV1>>,
        modulator_values: Vec<FixedQ32>,
        cell_journal: Arc<Mutex<CellOwnerJournalV1<W, K>>>,
        action_query: CellHistoricalCheckpointQueryV1,
        broadcast_artifacts: ArtifactRegistry,
        broadcast_artifact_id: StableId,
        bindings: Vec<PlasticityDynamicSignalBindingV1>,
        observed_at: u64,
        expires_at: u64,
    ) -> Result<Self, PlasticityOwnerEvidenceErrorV1>
    where
        W: AnchorWitnessStore + Send + 'static,
        K: CellKernelV1 + Send + 'static,
        K::Checkpoint: Send + 'static,
    {
        let read: CellActionReader = Box::new(move || {
            cell_journal
                .lock()
                .map_err(|_| PlasticityOwnerEvidenceErrorV1::Unavailable)?
                .witnessed_plasticity_action(&action_query)
                .map_err(|_| PlasticityOwnerEvidenceErrorV1::ContextMismatch)
        });
        let original = read()?;
        Self::with_eligibility_owner(
            original.objective_digest(),
            original.action_subject_digest(),
            ndu_owner_id,
            cell_owner_id,
            ndu_journal,
            modulator_values,
            DynamicEligibilityOwnerV1::Cell { original, read },
            broadcast_artifacts,
            broadcast_artifact_id,
            bindings,
            observed_at,
            expires_at,
        )
    }
}
