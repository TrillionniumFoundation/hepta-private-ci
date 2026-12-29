//! Opt-in host operations over two already opened local owners.
//! No acquisition, external dispatch policy, implicit activation or new log.
//! Only the host can establish the original trusted plan and file identities.
use super::Slot;
use super::observe;
use crate::AnchorWitnessStore;
use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellFrontierLinkV1;
use crate::CellInferenceReadbackPortV1;
use crate::CellInitializationProgressV1;
use crate::CellInputEncoderV1;
use crate::CellKernelV1;
use crate::CellPopulationRunV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::CellStepInputV1;
use crate::JournalAnchor;
use crate::NeuronInferenceControlPort;
use crate::canonical_cell_step_request_digest_v1;
use codex_hepta_types::Digest32;

/// Host-authenticated selection for a new run. The exact shared source head
/// covers all producers. Even a subsequent unrelated append requires review.
/// Supply the same original inputs and pins after reopening. No journal can
/// attest to a missing, never-submitted suffix of the initial plan.
#[derive(Clone, Copy)]
pub struct CellHostPlanV1<'p> {
    pub source_step: &'p CellStepInputV1,
    pub source_header: Digest32,
    pub source_head: JournalAnchor,
    pub initial: &'p [CellStepInputV1],
}

/// Each value is an observation only. No value authorizes another call.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHostProgressV1 {
    Hold,
    Initialize(usize),
    Continue,
    Retire(CellScopeV1),
    Closed,
}

impl<SW: AnchorWitnessStore, S: CellKernelV1, CW: AnchorWitnessStore, C: CellKernelV1>
    CellFrontierLinkV1<'_, SW, S, CW, C>
{
    /// Bind an exact source observation and the original first-step receipts
    /// even after later steps supersede their numerical checkpoints. No input
    /// is executed. Pending and uncertain writes must be resolved separately.
    pub fn host_progress(
        &self,
        plan: &CellHostPlanV1<'_>,
    ) -> Result<CellHostProgressV1, CellExecutionError> {
        self.selected_progress(plan, None)
    }

    // Only recovery may inspect the exact matching pending continuation. No
    // ordinary selection, initialization or retirement can use this exception.
    fn selected_progress(
        &self,
        plan: &CellHostPlanV1<'_>,
        recovering: Option<&CellStepInputV1>,
    ) -> Result<CellHostProgressV1, CellExecutionError> {
        use CellHostProgressV1 as State;

        if plan.initial.len() != self.dependents.len()
            || plan.initial.len() != self.consumer.specs.len()
            || !self
                .producers
                .iter()
                .any(|pin| pin.scope == plan.source_step.scope)
            || plan.source_step.source_frontier != self.active
            || plan.source_header.is_zero()
            || plan.source_head.sequence == 0
            || plan.source_head.checkpoint_digest.is_zero()
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let source = observe(self.source, self.producers, self.active, self.retired)?;
        let retiring = self.retired.is_some() && source.iter().all(|s| *s == Slot::Retired);
        if retiring && recovering.is_some() {
            return Ok(State::Hold);
        }
        if !retiring {
            if !source.iter().all(|s| *s == Slot::Current) {
                return Ok(State::Hold);
            }
            let observation = self.source.witnessed_step(plan.source_step)?;
            if observation.shared_frame_anchor != plan.source_head
                || observation.journal_header_digest != plan.source_header
            {
                return Ok(State::Hold);
            }
        }
        let mut retired = 0;
        let mut empty = None;
        let mut advanced = false;
        for (index, (pin, first)) in self.dependents.iter().zip(plan.initial).enumerate() {
            if pin.scope != first.scope || first.source_frontier != self.active {
                return Err(CellExecutionError::ScopeMismatch);
            }
            let spec = &self.consumer.specs[self.consumer.partition_index(&pin.scope)?];
            if spec.writer_epoch != pin.writer_epoch || spec.source_frontier != self.active {
                return Ok(State::Hold);
            }
            let journal = &self.consumer.journal;
            if let Some(pending) = journal.pending_inference(&pin.scope)? {
                let Some(step) = recovering.filter(|r| r.scope == pin.scope) else {
                    return Err(CellExecutionError::InferencePending);
                };
                if step.operation_id != pending.operation_id
                    || canonical_cell_step_request_digest_v1(&spec.definition, step)?
                        != pending.semantic_request_digest
                {
                    return Err(CellExecutionError::OperationConflict);
                }
            }
            let current = self.consumer.snapshot(&pin.scope)?;
            if current.definition_digest != pin.definition_digest {
                return Ok(State::Hold);
            }
            if retiring
                && index == retired
                && Some(current.source_frontier) == self.retired
                && current.writer_epoch == pin.retired_epoch
                && current.checkpoint.is_none()
            {
                retired += 1;
                continue;
            }
            if current.source_frontier != self.active || current.writer_epoch != pin.writer_epoch {
                return Ok(State::Hold);
            }
            if current.revision == 0 && current.checkpoint.is_none() {
                if advanced {
                    return Ok(State::Hold);
                }
                empty.get_or_insert(index);
                continue;
            }
            if empty.is_some() || current.revision == 0 || current.checkpoint.is_none() {
                return Ok(State::Hold);
            }
            let digest = canonical_cell_step_request_digest_v1(&spec.definition, first)?;
            let Some(record) = journal.lookup(&pin.scope, &first.operation_id, digest)? else {
                return Ok(State::Hold);
            };
            if !record.checkpoint_before.is_zero()
                || record.bundle_digest != spec.definition.bundle_digest
                || record.source_frontier != self.active
                || record.scope != pin.scope
            {
                return Ok(State::Hold);
            }
            advanced |= current.revision > 1;
        }
        self.consumer.journal.check_frontier_anchor()?;
        self.source.journal.check_frontier_anchor()?;
        if retiring {
            return Ok(self
                .dependents
                .get(retired)
                .map_or(State::Closed, |pin| State::Retire(pin.scope.clone())));
        }
        Ok(empty.map_or(State::Continue, State::Initialize))
    }

    /// Initialize at most one slot. The host must authenticate the entire
    /// selection including the uncommitted suffix and approve this request.
    pub fn initialize_selected(
        &mut self,
        plan: &CellHostPlanV1<'_>,
        encoder: &impl CellInputEncoderV1<C>,
        control: &mut impl NeuronInferenceControlPort,
        clock: impl FnMut() -> u64,
        approve: impl FnOnce(
            &CellPopulationRunV1<SW, S>,
            &CellPopulationRunV1<CW, C>,
            &CellStepInputV1,
        ) -> Result<bool, CellExecutionError>,
    ) -> Result<CellInitializationProgressV1, CellExecutionError> {
        let CellHostProgressV1::Initialize(next) = self.host_progress(plan)? else {
            return Ok(CellInitializationProgressV1::Hold);
        };
        self.initialize_one_if_selected(
            plan.initial,
            encoder,
            control,
            clock,
            |source, consumer, steps, index| {
                if index != next {
                    return Err(CellExecutionError::CommitConflict);
                }
                approve(source, consumer, &steps[index])
            },
        )
    }

    /// Continue only the checked cohort. The host still checks each request,
    /// current source rights and control leases, including on retry.
    pub fn step_selected(
        &mut self,
        plan: &CellHostPlanV1<'_>,
        encoder: &impl CellInputEncoderV1<C>,
        control: &mut impl NeuronInferenceControlPort,
        input: CellStepInputV1,
        clock: impl FnMut() -> u64,
        approve: impl FnOnce(
            &CellPopulationRunV1<SW, S>,
            &CellPopulationRunV1<CW, C>,
            &CellStepInputV1,
        ) -> Result<bool, CellExecutionError>,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        if self.host_progress(plan)? != CellHostProgressV1::Continue {
            return Ok(None);
        }
        self.step_if_current(encoder, control, input, clock, approve)
    }

    /// Recover one already admitted continuation of the selected, initialized
    /// cohort. Requires the host to authenticate the original owner, current
    /// source rights, readback policy, original input, encoder and clock epoch.
    /// A readback port must only inspect the original control request. This call
    /// cannot create admission, dispatch, release a reservation or grant use.
    ///
    /// A fresh approval is also required for a current receipt retry. A changed
    /// or retired source holds. An absent terminal observation remains pending.
    /// Resolve uncertain writes separately by reopening the same owners.
    pub fn recover_selected(
        &mut self,
        plan: &CellHostPlanV1<'_>,
        encoder: &impl CellInputEncoderV1<C>,
        readback: &mut impl CellInferenceReadbackPortV1,
        input: CellStepInputV1,
        clock: impl FnMut() -> u64,
        approve: impl FnOnce(
            &CellPopulationRunV1<SW, S>,
            &CellPopulationRunV1<CW, C>,
            &CellStepInputV1,
        ) -> Result<bool, CellExecutionError>,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        if !self.dependents.iter().any(|pin| pin.scope == input.scope) {
            return Err(CellExecutionError::ScopeMismatch);
        }
        if input.source_frontier != self.active {
            return Err(CellExecutionError::StaleSource);
        }
        if self.selected_progress(plan, Some(&input))? != CellHostProgressV1::Continue
            || !approve(self.source, self.consumer, &input)?
        {
            return Ok(None);
        }
        if self
            .consumer
            .journal
            .pending_inference(&input.scope)?
            .is_none()
        {
            return Ok(Some(self.consumer.witnessed_step(&input)?.receipt));
        }
        self.consumer
            .recover_step(encoder, readback, input, clock)
            .map(Some)
    }

    /// Retire one original consumer slot, including a never-started suffix.
    /// Requires a fully retired source and fresh, separate host approval for
    /// this exact scope, target frontier and epoch. Retirement is pinned by
    /// the trusted link, not by an old observation or a new inference permit.
    /// An error after writing requires reopening the same owners and checking
    /// progress. No automatic retry, adoption or inference.
    pub fn retire_selected_one(
        &mut self,
        plan: &CellHostPlanV1<'_>,
        approve: impl FnOnce(&CellScopeV1, Digest32, u64) -> Result<bool, CellExecutionError>,
    ) -> Result<CellHostProgressV1, CellExecutionError> {
        let status = self.host_progress(plan)?;
        let CellHostProgressV1::Retire(scope) = status else {
            return Ok(status);
        };
        let retired = self.retired.ok_or(CellExecutionError::InvalidInput)?;
        let pin = self
            .dependents
            .iter()
            .find(|p| p.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if !approve(&scope, retired, pin.retired_epoch)? {
            return Ok(CellHostProgressV1::Hold);
        }
        self.consumer
            .reset_at_frontier(&scope, retired, pin.retired_epoch)?;
        self.host_progress(plan)
    }
}
