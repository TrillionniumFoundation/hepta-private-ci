//! Optional continuation gate for two exclusively opened local Cell owners.
//!
//! Hosts supply an already-authenticated complete dependency set, plan and
//! ordered consumer retirement policy. No file, permit, model or relationship
//! is inferred here. The two journals do not commit atomically. The host must
//! route every dependent fresh request through the gate and decide when to
//! resume retirement. Direct, staged and historical APIs remain independent.

use super::CellPopulationRunV1;
use crate::AnchorWitnessStore;
use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellInputEncoderV1;
use crate::CellKernelV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::CellStepInputV1;
use crate::NeuronInferenceControlPort;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use std::collections::BTreeSet;

/// One independently pinned member in a host-selected dependency group.
/// The two owners may have different generations, epochs and group sizes.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellFrontierSlotV1 {
    pub scope: CellScopeV1,
    pub definition_digest: Digest32,
    pub generation: Generation,
    pub writer_epoch: u64,
    /// Ignored when no retirement frontier was supplied.
    pub retired_epoch: u64,
}

/// A point-in-time observation, never a dispatch or reset permit.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellFrontierProgressV1 {
    /// Every member is current. Selection and control checks still apply.
    CheckSelection,
    /// Incomplete source change or an unrecognized combination. Do nothing.
    Hold,
    /// Every producer is retired. The next consumer is named in plan order.
    ResetNext(CellScopeV1),
    /// All specified members match their retirement pins and have no state.
    Closed,
}

#[derive(Clone, Copy, Eq, PartialEq)]
enum Slot {
    Current,
    Retired,
    Other,
}

/// A borrowed local link. It holds no independent durable state.
/// After reopening both original journals, attach the same trusted pins.
/// Missing or uncertain owners must be recovered before attempting progress.
pub struct CellFrontierLinkV1<
    'a,
    SW: AnchorWitnessStore,
    S: CellKernelV1,
    CW: AnchorWitnessStore,
    C: CellKernelV1,
> {
    source: &'a CellPopulationRunV1<SW, S>,
    consumer: &'a mut CellPopulationRunV1<CW, C>,
    producers: &'a [CellFrontierSlotV1],
    dependents: &'a [CellFrontierSlotV1],
    active: Digest32,
    retired: Option<Digest32>,
}

fn validate<W: AnchorWitnessStore, K: CellKernelV1>(
    owner: &CellPopulationRunV1<W, K>,
    pins: &[CellFrontierSlotV1],
    retirement: bool,
) -> Result<(), CellExecutionError> {
    if pins.is_empty() || pins.len() > owner.specs.len() {
        return Err(CellExecutionError::InvalidInput);
    }
    let mut distinct = BTreeSet::new();
    for pin in pins {
        let index = owner.partition_index(&pin.scope)?;
        if !distinct.insert(&pin.scope.cell_id)
            || pin.writer_epoch == 0
            || (retirement && pin.retired_epoch <= pin.writer_epoch)
        {
            return Err(CellExecutionError::InvalidInput);
        }
        if owner.versions[index].1 != pin.definition_digest
            || owner.specs[index].definition.runtime.generation != pin.generation
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
    }
    Ok(())
}

fn observe<W: AnchorWitnessStore, K: CellKernelV1>(
    owner: &CellPopulationRunV1<W, K>,
    pins: &[CellFrontierSlotV1],
    active: Digest32,
    retired: Option<Digest32>,
) -> Result<Vec<Slot>, CellExecutionError> {
    let mut states = Vec::with_capacity(pins.len());
    for pin in pins {
        if owner.journal.pending_inference(&pin.scope)?.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        let current = owner.snapshot(&pin.scope)?;
        if current.definition_digest != pin.definition_digest {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let state = if current.source_frontier == active
            && current.writer_epoch == pin.writer_epoch
            && current.checkpoint.is_some()
        {
            Slot::Current
        } else if Some(current.source_frontier) == retired
            && current.writer_epoch == pin.retired_epoch
            && current.checkpoint.is_none()
        {
            Slot::Retired
        } else {
            Slot::Other
        };
        states.push(state);
    }
    owner.journal.check_frontier_anchor()?;
    Ok(states)
}

impl<'a, SW: AnchorWitnessStore, S: CellKernelV1, CW: AnchorWitnessStore, C: CellKernelV1>
    CellFrontierLinkV1<'a, SW, S, CW, C>
{
    /// Link distinct runs of the same principal and agent. Each list is
    /// nonempty, unique and bounded by its owner's admission table. With
    /// `None` retirement is disabled. Opening a link writes neither owner.
    pub fn attach(
        source: &'a CellPopulationRunV1<SW, S>,
        consumer: &'a mut CellPopulationRunV1<CW, C>,
        producers: &'a [CellFrontierSlotV1],
        dependents: &'a [CellFrontierSlotV1],
        active: Digest32,
        retired: Option<Digest32>,
    ) -> Result<Self, CellExecutionError> {
        if active.is_zero() || retired.is_some_and(|d| d.is_zero() || d == active) {
            return Err(CellExecutionError::InvalidInput);
        }
        validate(source, producers, retired.is_some())?;
        validate(consumer, dependents, retired.is_some())?;
        let a = &producers[0].scope;
        let b = &dependents[0].scope;
        if a.principal_digest.is_zero()
            || a.principal_digest != b.principal_digest
            || a.agent_id != b.agent_id
            || a.run_id == b.run_id
        {
            return Err(CellExecutionError::ScopeMismatch);
        }
        Ok(Self {
            source,
            consumer,
            producers,
            dependents,
            active,
            retired,
        })
    }

    /// Recheck both owners and independent anchors. Only a contiguous retired
    /// prefix followed by the original live suffix may advance.
    pub fn progress(&self) -> Result<CellFrontierProgressV1, CellExecutionError> {
        use CellFrontierProgressV1 as Progress;

        let source = observe(self.source, self.producers, self.active, self.retired)?;
        let consumer = observe(self.consumer, self.dependents, self.active, self.retired)?;
        if source.iter().chain(&consumer).all(|s| *s == Slot::Current) {
            return Ok(Progress::CheckSelection);
        }
        if self.retired.is_none() || !source.iter().all(|s| *s == Slot::Retired) {
            return Ok(Progress::Hold);
        }
        let Some(next) = consumer.iter().position(|s| *s != Slot::Retired) else {
            return Ok(Progress::Closed);
        };
        if !consumer[next..].iter().all(|s| *s == Slot::Current) {
            return Ok(Progress::Hold);
        }
        Ok(Progress::ResetNext(self.dependents[next].scope.clone()))
    }

    /// Explicit host request to retire at most one authorized dependent.
    /// On an error re-read both owners, recovering uncertain journals first.
    /// The reset may already be durable if the final observation failed.
    pub fn reconcile_one(&mut self) -> Result<CellFrontierProgressV1, CellExecutionError> {
        let state = self.progress()?;
        let CellFrontierProgressV1::ResetNext(scope) = state else {
            return Ok(state);
        };
        let retired = self.retired.ok_or(CellExecutionError::InvalidInput)?;
        let pin = self
            .dependents
            .iter()
            .find(|pin| pin.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        self.consumer
            .reset_at_frontier(&scope, retired, pin.retired_epoch)?;
        self.progress()
    }

    /// Only for continuing already admitted runs. The host must validate
    /// current selection and the request via the callback, and still enforce
    /// live leases through its normal control port. A hold or declined
    /// selection returns None without entering the consumer. Exact retries
    /// on a live link retain the ordinary step's replay semantics.
    pub fn step_if_current(
        &mut self,
        encoder: &impl CellInputEncoderV1<C>,
        control: &mut impl NeuronInferenceControlPort,
        input: CellStepInputV1,
        clock_micros: impl FnMut() -> u64,
        check_selection: impl FnOnce(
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
        if self.progress()? != CellFrontierProgressV1::CheckSelection
            || !check_selection(self.source, self.consumer, &input)?
        {
            return Ok(None);
        }
        self.consumer
            .step(encoder, control, input, clock_micros)
            .map(Some)
    }
}

/// Result for one explicitly requested first-step operation on a new cohort.
/// No variant grants permission for an ordinary continuation or an effect.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellInitializationProgressV1 {
    /// Ineligible owner state or a declined selection. No new step.
    Hold,
    /// One previously empty member has now committed its first step.
    Committed {
        index: usize,
        receipt: Box<CellDecisionReceiptV1>,
    },
    /// Every slot already holds its exact first commit. No step was executed.
    Complete,
}

impl<'a, SW: AnchorWitnessStore, S: CellKernelV1, CW: AnchorWitnessStore, C: CellKernelV1>
    CellFrontierLinkV1<'a, SW, S, CW, C>
{
    /// Start or resume a newly selected cohort, at most one first step per
    /// call. The host must pin and resupply the entire authenticated ordered
    /// plan and both original, exclusive owners. The journal binds committed
    /// inputs only. It cannot attest an unsubmitted suffix or confer selection.
    ///
    /// Supply all consumer slots, in the same order as the dependent pins.
    /// Only a witnessed prefix of exact first commits followed by untouched
    /// revision-zero slots can advance. A pending inference requires existing
    /// readback and is never dispatched here. Recover uncertain journals first.
    /// A declined selection, partial retirement or later step does not initialize
    /// another slot. Ordinary continuation and retirement behavior is unchanged.
    /// The control port must still validate all live leases and deadlines.
    pub fn initialize_one_if_selected(
        &mut self,
        initial: &[CellStepInputV1],
        encoder: &impl CellInputEncoderV1<C>,
        control: &mut impl NeuronInferenceControlPort,
        clock_micros: impl FnMut() -> u64,
        check_selection: impl FnOnce(
            &CellPopulationRunV1<SW, S>,
            &CellPopulationRunV1<CW, C>,
            &[CellStepInputV1],
            usize,
        ) -> Result<bool, CellExecutionError>,
    ) -> Result<CellInitializationProgressV1, CellExecutionError> {
        use CellInitializationProgressV1 as Progress;

        if initial.len() != self.dependents.len() || initial.len() != self.consumer.specs.len() {
            return Err(CellExecutionError::InvalidInput);
        }
        let source = observe(self.source, self.producers, self.active, self.retired)?;
        if !source.iter().all(|s| *s == Slot::Current) {
            return Ok(Progress::Hold);
        }
        let mut prefix = 0;
        for (index, (pin, input)) in self.dependents.iter().zip(initial).enumerate() {
            if pin.scope != input.scope {
                return Err(CellExecutionError::ScopeMismatch);
            }
            if input.source_frontier != self.active {
                return Err(CellExecutionError::StaleSource);
            }
            if self
                .consumer
                .journal
                .pending_inference(&pin.scope)?
                .is_some()
            {
                return Err(CellExecutionError::InferencePending);
            }
            let state = self.consumer.snapshot(&pin.scope)?;
            if state.source_frontier != self.active
                || state.writer_epoch != pin.writer_epoch
                || state.definition_digest != pin.definition_digest
            {
                return Ok(Progress::Hold);
            }
            match (state.revision, state.checkpoint.is_some()) {
                (0, false) => {}
                (1, true) if index == prefix => {
                    self.consumer.witnessed_step(input)?;
                    prefix += 1;
                }
                _ => return Ok(Progress::Hold),
            }
        }
        self.consumer.journal.check_frontier_anchor()?;
        self.source.journal.check_frontier_anchor()?;
        let Some(next) = initial.get(prefix) else {
            return Ok(Progress::Complete);
        };
        if !check_selection(self.source, self.consumer, initial, prefix)? {
            return Ok(Progress::Hold);
        }
        let receipt = self
            .consumer
            .step(encoder, control, next.clone(), clock_micros)?;
        Ok(Progress::Committed {
            index: prefix,
            receipt: Box::new(receipt),
        })
    }
}

#[path = "cell_population_selected.rs"]
mod selected;
pub use selected::CellHostPlanV1;
pub use selected::CellHostProgressV1;
