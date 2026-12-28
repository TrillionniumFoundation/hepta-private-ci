use super::*;

/// A deterministic phase identity derived from an already durable lifecycle
/// predecessor. It is ordinary data, not permission to contact a provider.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellSplitEffectPhaseV1 {
    Evaluation,
    Canary,
    Retirement,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitEffectRequestV1 {
    pub observation_owner_id: StableId,
    pub split_id: StableId,
    pub proposal_receipt_digest: Digest32,
    pub subject_digest: Digest32,
    pub phase: CellSplitEffectPhaseV1,
    pub phase_contract_digest: Digest32,
    pub predecessor_sequence: u64,
    pub predecessor_digest: Digest32,
}

impl CellSplitEffectRequestV1 {
    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-split.effect-request.v1".to_vec();
        push_id(&mut bytes, &self.observation_owner_id);
        push_id(&mut bytes, &self.split_id);
        for value in [
            self.proposal_receipt_digest,
            self.subject_digest,
            self.phase_contract_digest,
            self.predecessor_digest,
        ] {
            bytes.extend_from_slice(value.as_array());
        }
        bytes.push(match self.phase {
            CellSplitEffectPhaseV1::Evaluation => 0,
            CellSplitEffectPhaseV1::Canary => 1,
            CellSplitEffectPhaseV1::Retirement => 2,
        });
        bytes.extend_from_slice(&self.predecessor_sequence.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

/// Reference to the external owner's retained, immutable completion record.
/// Nonzero fields bind metadata only. The registered owner must independently
/// establish authorized completion and preserve the full result for recovery.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitOwnerCompletionV1<T> {
    pub request: CellSplitEffectRequestV1,
    pub owner_id: StableId,
    pub record_id: StableId,
    pub record_digest: Digest32,
    pub value: T,
}

impl<T> CellSplitOwnerCompletionV1<T> {
    pub(super) fn validate_for(
        &self,
        request: &CellSplitEffectRequestV1,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        if &self.request != request
            || self.owner_id != request.observation_owner_id
            || self.owner_id.as_str().is_empty()
            || self.record_id.as_str().is_empty()
            || self.record_digest.is_zero()
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "effect owner completion",
            ));
        }
        Ok(())
    }

    #[must_use]
    pub fn reference_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-split.owner-completion.v1".to_vec();
        bytes.extend_from_slice(self.request.content_digest().as_array());
        push_id(&mut bytes, &self.owner_id);
        push_id(&mut bytes, &self.record_id);
        bytes.extend_from_slice(self.record_digest.as_array());
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellSplitEffectObservationV1<T> {
    NotObserved,
    Pending,
    Indeterminate,
    Completed(CellSplitOwnerCompletionV1<T>),
}

/// A typed host observation of the planned parent retirement. Constructing
/// these fields does not perform drain, deletion, final use, or authorization.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitRetirementReceiptV1 {
    pub parent_cell_id: StableId,
    pub predecessor_generation: Generation,
    pub parent_scope_digest: Digest32,
    pub drain_watermark_digest: Digest32,
    pub tombstone_digest: Digest32,
    pub deletion_lineage_digest: Digest32,
    pub rollback_digest: Digest32,
}

impl CellSplitRetirementReceiptV1 {
    pub(super) fn validate_for(
        &self,
        split: &CellSplitV1,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        if split.retirement.disposition != codex_hepta_types::CellParentDispositionV1::Retire
            || self.parent_cell_id != split.parent_cell_id
            || self.predecessor_generation != split.predecessor_generation
            || self.parent_scope_digest != split.parent_scope_digest
            || self.drain_watermark_digest != split.retirement.drain_watermark_digest
            || self.tombstone_digest != split.retirement.tombstone_digest
            || self.deletion_lineage_digest != split.retirement.deletion_lineage_digest
            || self.rollback_digest != split.retirement.rollback_digest
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "retirement completion plan",
            ));
        }
        Ok(())
    }
}

/// Read-only observation seam to a registered durable effect owner.
///
/// Implementations must not dispatch from these methods. The external owner
/// persists its attempt identity before contact and retains the full typed
/// result before reporting Completed. Final-use admission, fresh trust/clock
/// checks, provider status, and at-most-once recovery remain that owner's work.
/// This coordinator never turns NotObserved/Pending/Indeterminate or an I/O
/// error into permission to retry, quarantine, rollback, or declare completion.
pub trait CellSplitAutomationExecutorV1 {
    type Error: fmt::Display;

    /// Stable registration identity supplied by the host, not an authority token.
    fn observation_owner_id(&self) -> &StableId;

    fn observe_evaluation(
        &mut self,
        request: &CellSplitEffectRequestV1,
        split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitLongHorizonEvaluationReceiptV1>, Self::Error>;

    fn observe_canary(
        &mut self,
        request: &CellSplitEffectRequestV1,
        split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitCanaryReceiptV1>, Self::Error>;

    fn observe_retirement(
        &mut self,
        request: &CellSplitEffectRequestV1,
        split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitRetirementReceiptV1>, Self::Error>;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellSplitObservationStateV1 {
    NotObserved,
    Pending,
    Indeterminate,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitAutomationOutcomeV1 {
    /// Stored journal state, not independent proof of external completion.
    pub state: CellSplitLifecycleStateV1,
    pub journal_head_digest: Digest32,
    pub proposal_digest: Digest32,
    /// Observation request only; never an executable or authorized effect.
    pub awaiting_owner: Option<(CellSplitEffectRequestV1, CellSplitObservationStateV1)>,
    /// Reference to the separately retained typed retirement completion.
    pub retirement_completion_digest: Option<Digest32>,
}

pub(super) fn phase_request(
    observation_owner_id: &StableId,
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
    journal: &CellSplitLifecycleJournalV1,
    phase: CellSplitEffectPhaseV1,
) -> Result<CellSplitEffectRequestV1, CellSplitAutomationErrorV1> {
    let expected = match phase {
        CellSplitEffectPhaseV1::Evaluation => CellSplitLifecycleStateV1::EvaluationPending,
        CellSplitEffectPhaseV1::Canary => CellSplitLifecycleStateV1::CanaryRunning,
        CellSplitEffectPhaseV1::Retirement => CellSplitLifecycleStateV1::Retained,
    };
    if observation_owner_id.as_str().is_empty() || journal.current_state != expected {
        return Err(CellSplitAutomationErrorV1::Binding(
            "effect predecessor state",
        ));
    }
    let subject = split
        .evaluation_subject_digest()
        .map_err(|_| CellSplitAutomationErrorV1::Binding("effect split subject"))?;
    let phase_contract_digest = if phase == CellSplitEffectPhaseV1::Evaluation {
        subject
    } else {
        split
            .content_digest()
            .map_err(|_| CellSplitAutomationErrorV1::Binding("evaluated contract"))?
    };
    Ok(CellSplitEffectRequestV1 {
        observation_owner_id: observation_owner_id.clone(),
        split_id: split.split_id.clone(),
        proposal_receipt_digest: proposal.receipt_digest,
        subject_digest: subject,
        phase,
        phase_contract_digest,
        predecessor_sequence: journal.events.len() as u64,
        predecessor_digest: journal.head_digest,
    })
}

pub(super) fn validate_observation_owner<E: CellSplitAutomationExecutorV1>(
    executor: &E,
    expected: &StableId,
) -> Result<(), CellSplitAutomationErrorV1> {
    if executor.observation_owner_id() != expected {
        return Err(CellSplitAutomationErrorV1::Binding(
            "observation owner changed",
        ));
    }
    Ok(())
}

pub(super) fn observation_result<T>(
    observation: CellSplitEffectObservationV1<T>,
    request: &CellSplitEffectRequestV1,
) -> Result<
    Result<CellSplitOwnerCompletionV1<T>, CellSplitObservationStateV1>,
    CellSplitAutomationErrorV1,
> {
    match observation {
        CellSplitEffectObservationV1::Completed(completion) => {
            completion.validate_for(request)?;
            Ok(Ok(completion))
        }
        CellSplitEffectObservationV1::NotObserved => {
            Ok(Err(CellSplitObservationStateV1::NotObserved))
        }
        CellSplitEffectObservationV1::Pending => Ok(Err(CellSplitObservationStateV1::Pending)),
        CellSplitEffectObservationV1::Indeterminate => {
            Ok(Err(CellSplitObservationStateV1::Indeterminate))
        }
    }
}
