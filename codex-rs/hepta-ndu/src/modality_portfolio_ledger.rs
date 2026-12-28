//! Prepaid counted-Riccati choice with separate reservation, payment, evaluation
//! completion, task execution and ACK. This is an in-memory owner wrapper.
//! Unknown fees/timing and failed work are fenced; no refund or reset is implied.
//!
//! Only a fixed applicable non-refundable evaluation fee is supported. A point
//! table is valued at the declared evaluation completion clock and paid C;
//! actual completion must match before the owner choice is committed. This does
//! not justify arbitrary post-hoc CPU-to-utility conversion. For uncertain
//! (C,t), a future uniform-interval contract is required instead of this entry.

use crate::CountedPortfolioErrorV1;
use crate::CountedPortfolioTableV1;
use crate::F32PortfolioError;
use crate::F32PortfolioInputV1;
use crate::InformationCostErrorV1;
use crate::InformationPhaseV1;
use crate::ModalityPortfolioPhaseV1;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

#[path = "modality_portfolio_episode.rs"]
mod episode;
#[path = "modality_portfolio_preference.rs"]
mod preference_adoption;
pub use episode::EpisodePortfolioErrorV1;
pub use episode::EpisodePortfolioLedgerV1;
pub use episode::EpisodePreferenceUseV1;
pub use episode::EpisodeRejectedReceiptV1;

#[path = "modality_portfolio_ledger_state.rs"]
mod state;
pub use state::RiccatiLedgerAttemptV1;
pub use state::RiccatiLedgerClockV1;
pub use state::RiccatiLedgerCompletionV1;
pub use state::RiccatiLedgerOriginV1;
pub use state::RiccatiLedgerPaymentV1;
pub use state::RiccatiLedgerPhaseV1;
pub use state::RiccatiPortfolioLedgerV1;

#[derive(Debug)]
pub enum RiccatiLedgerErrorV1 {
    Phase,
    Binding,
    UnknownCost,
    CostDomain,
    Clock,
    Continuation,
    RequiresAuthorizedPreference,
    Cost(InformationCostErrorV1),
    Choice(CountedPortfolioErrorV1),
    Encoder(F32PortfolioError),
}

impl fmt::Display for RiccatiLedgerErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for RiccatiLedgerErrorV1 {}

impl RiccatiPortfolioLedgerV1 {
    /// Evaluate once using the original immutable model/counts and one shared
    /// cumulative WorkControl counter across the complete eligible five-menu.
    /// The proposed owner is private until the evaluation clock is acknowledged.
    pub fn evaluate(
        &mut self,
        model: &JointWorldModelV1,
        table: &CountedPortfolioTableV1,
        control: &WorkControlV1,
    ) -> Result<(), RiccatiLedgerErrorV1> {
        let mut meter = crate::episode_work_meter::LocalWorkMeter::new(control);
        self.evaluate_metered(model, table, &mut meter)
    }

    pub(super) fn evaluate_metered(
        &mut self,
        model: &JointWorldModelV1,
        table: &CountedPortfolioTableV1,
        meter: &mut dyn crate::episode_work_meter::WorkMeter,
    ) -> Result<(), RiccatiLedgerErrorV1> {
        if self.phase != RiccatiLedgerPhaseV1::EvaluationPaid {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        let agrees = table.context == *self.valuation_context()?
            && table.query_digest == self.origin.query_digest
            && table.snapshot == self.snapshot();
        self.phase = RiccatiLedgerPhaseV1::Blocked;
        if !agrees {
            self.block("table does not bind the settled cost and projected clock");
            return Err(RiccatiLedgerErrorV1::Binding);
        }
        let mut trial = self.session.clone();
        let snapshot = trial.snapshot();
        let p = self.pending.as_mut().ok_or(RiccatiLedgerErrorV1::Phase)?;
        let result = trial.choose_counted_riccati_metered(
            snapshot,
            model,
            &self.origin.action_map,
            table,
            meter,
            &mut p.work,
        );
        match result {
            Ok(choice) => {
                p.choice = Some(choice);
                p.trial = Some(trial);
                self.phase = RiccatiLedgerPhaseV1::Evaluated;
                Ok(())
            }
            Err(error) => {
                self.block(&format!("counted evaluation failed: {error}"));
                Err(RiccatiLedgerErrorV1::Choice(error))
            }
        }
    }

    /// A successful numerical result alone neither proves elapsed time nor
    /// commits task MACs. Point-table ranking is accepted only at its own state.
    pub fn confirm_evaluation(
        &mut self,
        observed: RiccatiLedgerClockV1,
    ) -> Result<Digest32, RiccatiLedgerErrorV1> {
        if self.phase != RiccatiLedgerPhaseV1::Evaluated {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        let p = self.pending.as_mut().ok_or(RiccatiLedgerErrorV1::Phase)?;
        p.evaluation_clock = Some(observed);
        let valid = observed.receipt_digest != Digest32::ZERO
            && observed.intent_digest == p.intent_digest
            && observed.contract_digest == self.origin.clock_contract_digest
            && observed.clock == p.projected_evaluation_clock;
        if !valid {
            self.block("evaluation ended outside the valued point clock contract");
            return Err(RiccatiLedgerErrorV1::Clock);
        }
        let context = p
            .valuation_context
            .clone()
            .ok_or(RiccatiLedgerErrorV1::Phase)?;
        let choice = p.choice.as_ref().ok_or(RiccatiLedgerErrorV1::Phase)?;
        if choice.before != self.session.snapshot()
            || Some(context.accumulated_cost_q32) != self.paid_cost
        {
            self.block("owner or paid cost changed before selection commit");
            return Err(RiccatiLedgerErrorV1::Binding);
        }
        self.context.clock = observed.clock;
        self.context.accumulated_cost_q32 = context.accumulated_cost_q32;
        let fee = p.work.rows[usize::from(choice.selected_index)]
            .as_ref()
            .ok_or(RiccatiLedgerErrorV1::Phase)?
            .service
            .terminal_fee_q32;
        let event = self.journal.reserve_phase(
            &p.information_context,
            InformationPhaseV1::Execute,
            self.origin.accounting_manifest_digest,
            fee,
        );
        let event = match event {
            Ok(event) => event,
            Err(error) => {
                self.block("task reservation failed after paid evaluation");
                return Err(RiccatiLedgerErrorV1::Cost(error));
            }
        };
        let p = self.pending.as_mut().ok_or(RiccatiLedgerErrorV1::Phase)?;
        p.service_event = Some(event);
        self.session = p.trial.take().ok_or(RiccatiLedgerErrorV1::Phase)?;
        self.phase = RiccatiLedgerPhaseV1::ServiceReserved;
        Ok(event)
    }

    /// One real F32 forward. Failure retains the already charged owner pending
    /// state and payment; there is no automatic second forward or new selection.
    /// A successful original neural ACK still needs the separate clock/state ACK.
    pub fn run_refinement<D: SharedEncoderDriver>(
        &mut self,
        encoder: &mut SharedEncoderOwnerV1<D>,
        input: F32PortfolioInputV1<'_>,
    ) -> Result<(), RiccatiLedgerErrorV1> {
        if self.phase != RiccatiLedgerPhaseV1::ServicePaid
            || !matches!(
                self.session.snapshot().phase,
                ModalityPortfolioPhaseV1::AwaitRefinement(_)
            )
        {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        let p = self.pending.as_mut().ok_or(RiccatiLedgerErrorV1::Phase)?;
        if p.effect_attempted {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        p.effect_attempted = true;
        self.phase = RiccatiLedgerPhaseV1::Blocked;
        let result = self
            .session
            .refine_from_f32(self.session.snapshot(), encoder, input);
        self.pending
            .as_mut()
            .ok_or(RiccatiLedgerErrorV1::Phase)?
            .effect_returned = true;
        match result {
            Ok(()) => {
                self.phase = RiccatiLedgerPhaseV1::EffectReturned;
                Ok(())
            }
            Err(error) => {
                self.block(&format!("actual encoder call failed: {error}"));
                Err(RiccatiLedgerErrorV1::Encoder(error))
            }
        }
    }

    /// Registers one external decoder invocation intent, not a decoder return.
    /// The external execution owner supplies actual artifacts and preserves its
    /// own receipt; this wrapper does not synthesize a natural decoder.
    pub fn begin_output(&mut self) -> Result<(), RiccatiLedgerErrorV1> {
        if self.phase != RiccatiLedgerPhaseV1::ServicePaid
            || self.session.snapshot().phase != ModalityPortfolioPhaseV1::AwaitOutputs
        {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        let p = self.pending.as_mut().ok_or(RiccatiLedgerErrorV1::Phase)?;
        if p.effect_attempted {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        p.effect_attempted = true;
        self.phase = RiccatiLedgerPhaseV1::OutputPending;
        Ok(())
    }

    /// The original owner hashes the actual four byte artifacts in canonical
    /// text/image/audio/video order. This does not authenticate semantic quality.
    pub fn record_outputs(&mut self, outputs: [&[u8]; 4]) -> Result<(), RiccatiLedgerErrorV1> {
        if self.phase != RiccatiLedgerPhaseV1::OutputPending {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        self.phase = RiccatiLedgerPhaseV1::Blocked;
        let result = self
            .session
            .confirm_output_bytes(self.session.snapshot(), outputs);
        self.pending
            .as_mut()
            .ok_or(RiccatiLedgerErrorV1::Phase)?
            .effect_returned = true;
        match result {
            Ok(()) => {
                self.phase = RiccatiLedgerPhaseV1::EffectReturned;
                Ok(())
            }
            Err(error) => {
                self.block(&format!("output acknowledgment failed: {error}"));
                Err(RiccatiLedgerErrorV1::Encoder(error))
            }
        }
    }

    /// Only a genuine completion matching the selected conditional atom, clock
    /// and prepaid cost can expose the next Ready boundary. Outcome is a join
    /// key, not an extra reward and not permission to reveal a hidden label.
    pub fn confirm_service(
        &mut self,
        observation: RiccatiLedgerCompletionV1,
    ) -> Result<(), RiccatiLedgerErrorV1> {
        if self.phase != RiccatiLedgerPhaseV1::EffectReturned {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        let p = self.pending.as_mut().ok_or(RiccatiLedgerErrorV1::Phase)?;
        p.completion = Some(observation.clone());
        let selected = p
            .choice
            .as_ref()
            .ok_or(RiccatiLedgerErrorV1::Phase)?
            .selected_index;
        let row = p.work.rows[usize::from(selected)]
            .as_ref()
            .ok_or(RiccatiLedgerErrorV1::Phase)?;
        let clock = observation.observed_clock;
        let valid = !clock.receipt_digest.is_zero()
            && !observation.observable_binding_digest.is_zero()
            && clock.intent_digest == p.intent_digest
            && clock.contract_digest == self.origin.clock_contract_digest
            && clock.clock == row.numeric.projected_child_clock
            && self.paid_cost == Some(row.numeric.projected_child_cost_q32)
            && row.prediction.atoms.iter().any(|atom| {
                atom.next_state_id == observation.next_state_id
                    && atom.outcome == observation.outcome
            });
        if !valid {
            self.block("completion does not join the selected clock/cost/public atom");
            return Err(RiccatiLedgerErrorV1::Continuation);
        }
        let expected_phase = if selected == 0 {
            ModalityPortfolioPhaseV1::Sealed
        } else {
            ModalityPortfolioPhaseV1::Ready
        };
        if self.session.snapshot().phase != expected_phase {
            self.block("missing original task acknowledgment");
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        self.context.clock = clock.clock;
        self.context.accumulated_cost_q32 = row.numeric.projected_child_cost_q32;
        self.context.state_id = observation.next_state_id;
        self.phase = if selected == 0 {
            RiccatiLedgerPhaseV1::Sealed
        } else {
            RiccatiLedgerPhaseV1::Ready
        };
        self.history
            .push(self.pending.take().ok_or(RiccatiLedgerErrorV1::Phase)?);
        Ok(())
    }

    /// Preserve an externally unknown effect. The execution owner must resume
    /// the same operation; this version intentionally provides no reset/replay.
    pub fn record_unknown_effect(
        &mut self,
        receipt_digest: Digest32,
    ) -> Result<(), RiccatiLedgerErrorV1> {
        if receipt_digest.is_zero()
            || self.pending.is_none()
            || matches!(
                self.phase,
                RiccatiLedgerPhaseV1::Ready | RiccatiLedgerPhaseV1::Sealed
            )
        {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        let pending = self.pending.as_mut().ok_or(RiccatiLedgerErrorV1::Phase)?;
        if pending.unknown_effect_receipt.is_some() {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        pending.unknown_effect_receipt = Some(receipt_digest);
        self.block("external effect unknown; paid fees and original intent retained");
        Ok(())
    }
}

// The sibling ledger tests are registered under the existing F32 fixture module.
