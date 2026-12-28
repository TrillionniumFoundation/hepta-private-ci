//! In-memory Riccati owner ledger state, reusing InformationCostJournalV1.
//! No durable ownership, payment authentication, or physical clock is invented.

use super::RiccatiLedgerErrorV1;
use crate::CountedPortfolioActionMapV1;
use crate::CountedPortfolioChoiceV1;
use crate::CountedPortfolioContextV1;
use crate::CountedPortfolioWorkV1;
use crate::F32PortfolioSessionV1;
use crate::InformationContextV1;
use crate::InformationCostJournalV1;
use crate::InformationCostObservationV1;
use crate::InformationPhaseV1;
use crate::ModalityPortfolioPhaseV1;
use crate::ModalityPortfolioSnapshotV1;
use crate::counted_riccati_profile_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

const Q: i64 = 1_i64 << 32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RiccatiLedgerPhaseV1 {
    Ready,
    EvaluationReserved,
    EvaluationPaid,
    Evaluated,
    ServiceReserved,
    ServicePaid,
    OutputPending,
    EffectReturned,
    Blocked,
    Sealed,
}

/// The caller authenticates the prefix payment, model semantics and clock law.
/// Origin C includes all applicable initialization/encoder/commit costs already
/// incurred. This is not a claim that arbitrary real-time latency is predictable.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiLedgerOriginV1 {
    pub owner_epoch_digest: Digest32,
    pub prefix_receipt_digest: Digest32,
    pub accounting_manifest_digest: Digest32,
    pub clock_contract_digest: Digest32,
    pub maximum_new_reservations: FixedQ32,
    pub query_digest: Digest32,
    pub action_map: CountedPortfolioActionMapV1,
    pub context: CountedPortfolioContextV1,
}

/// Evidence of an actual non-refundable payment, never a reservation-as-payment.
/// Unknown is retained and fences this version; it cannot be reset to zero.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RiccatiLedgerPaymentV1 {
    pub event_id: Digest32,
    pub receipt_digest: Digest32,
    pub observation: InformationCostObservationV1,
}

/// A clock reading admitted under the origin's fixed clock mapping contract.
/// Clock ticks are not automatically host seconds.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RiccatiLedgerClockV1 {
    pub intent_digest: Digest32,
    pub receipt_digest: Digest32,
    pub contract_digest: Digest32,
    pub clock: u8,
}

/// The caller must establish that this is a legal PUBLIC completion observation.
/// A hidden training label cannot become an actor input merely through this type.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiLedgerCompletionV1 {
    pub observed_clock: RiccatiLedgerClockV1,
    pub observable_binding_digest: Digest32,
    pub next_state_id: StableId,
    pub outcome: FixedQ32,
}

/// Full failed/unknown prefix remains inspectable; no reset/refund/retry API.
#[derive(Debug)]
pub struct RiccatiLedgerAttemptV1 {
    pub intent_digest: Digest32,
    pub information_context: InformationContextV1,
    pub valuation_context: Option<CountedPortfolioContextV1>,
    pub projected_evaluation_clock: u8,
    pub plan_event: Digest32,
    pub service_event: Option<Digest32>,
    pub evaluation_payment: Option<RiccatiLedgerPaymentV1>,
    pub service_payment: Option<RiccatiLedgerPaymentV1>,
    pub evaluation_clock: Option<RiccatiLedgerClockV1>,
    pub completion: Option<RiccatiLedgerCompletionV1>,
    pub unknown_effect_receipt: Option<Digest32>,
    pub work: CountedPortfolioWorkV1,
    pub choice: Option<CountedPortfolioChoiceV1>,
    pub effect_attempted: bool,
    pub effect_returned: bool,
    pub error: Option<String>,
    pub(super) trial: Option<F32PortfolioSessionV1>,
}

/// The private F32 owner cannot be reselected while ledger work is pending.
/// This type is intentionally not Clone. External copies of old sessions and
/// cross-process durability remain the execution owner's responsibility.
#[derive(Debug)]
pub struct RiccatiPortfolioLedgerV1 {
    pub(super) session: F32PortfolioSessionV1,
    pub(super) origin: RiccatiLedgerOriginV1,
    pub(super) context: CountedPortfolioContextV1,
    pub(super) journal: InformationCostJournalV1,
    pub(super) phase: RiccatiLedgerPhaseV1,
    pub(super) paid_cost: Option<FixedQ32>,
    pub(super) pending: Option<RiccatiLedgerAttemptV1>,
    pub(super) history: Vec<RiccatiLedgerAttemptV1>,
    pub(super) preference_source: Option<crate::preference_artifact::AdoptedPreference>,
}

impl RiccatiPortfolioLedgerV1 {
    pub fn new(
        session: F32PortfolioSessionV1,
        origin: RiccatiLedgerOriginV1,
    ) -> Result<Self, RiccatiLedgerErrorV1> {
        let snapshot = session.snapshot();
        let c = &origin.context;
        let digests = [
            origin.owner_epoch_digest,
            origin.prefix_receipt_digest,
            origin.accounting_manifest_digest,
            origin.clock_contract_digest,
            origin.query_digest,
            c.dataset_digest,
            c.model_digest,
            c.objective_digest,
            c.units_digest,
            c.continuation_digest,
            c.preference_digest,
        ];
        if snapshot.phase != ModalityPortfolioPhaseV1::Ready
            || snapshot.version != 0
            || digests.iter().any(|d| d.is_zero())
            || c.clock > c.deadline
            || c.deadline > 11
            || c.accumulated_cost_q32.raw() < 0
            || c.accumulated_cost_q32.raw() > 4 * Q
            || c.preference_axes_q32
                .iter()
                .any(|p| !(-Q..=Q).contains(&p.raw()))
            || origin.maximum_new_reservations.raw() < 0
            || origin.maximum_new_reservations.raw() > 4 * Q
        {
            return Err(RiccatiLedgerErrorV1::Binding);
        }
        let journal = InformationCostJournalV1::new(
            origin.owner_epoch_digest,
            origin.accounting_manifest_digest,
            origin.maximum_new_reservations,
        )
        .map_err(RiccatiLedgerErrorV1::Cost)?;
        Ok(Self {
            context: origin.context.clone(),
            paid_cost: Some(c.accumulated_cost_q32),
            session,
            origin,
            journal,
            phase: RiccatiLedgerPhaseV1::Ready,
            pending: None,
            history: Vec::new(),
            preference_source: None,
        })
    }

    pub fn snapshot(&self) -> ModalityPortfolioSnapshotV1 {
        self.session.snapshot()
    }
    pub fn phase(&self) -> RiccatiLedgerPhaseV1 {
        self.phase
    }
    pub fn last_committed_clock(&self) -> u8 {
        self.context.clock
    }
    pub fn known_paid_cost(&self) -> Option<FixedQ32> {
        self.paid_cost
    }
    pub fn journal(&self) -> &InformationCostJournalV1 {
        &self.journal
    }
    pub fn pending(&self) -> Option<&RiccatiLedgerAttemptV1> {
        self.pending.as_ref()
    }
    pub fn history(&self) -> &[RiccatiLedgerAttemptV1] {
        &self.history
    }
    pub fn latents(&self) -> &[crate::F32PortfolioLatentV1; 4] {
        self.session.latents()
    }
    pub fn output_digests(&self) -> Option<[Digest32; 4]> {
        self.session.output_digests()
    }

    /// Reserve first; this does NOT add to C or acknowledge any completion.
    /// projected_clock must later match a genuine completion observation before
    /// the proposed owner choice can be committed. A mismatch fences the choice.
    pub fn reserve_evaluation(
        &mut self,
        expected: ModalityPortfolioSnapshotV1,
        intent: Digest32,
        fee_upper: FixedQ32,
        projected_clock: u8,
    ) -> Result<Digest32, RiccatiLedgerErrorV1> {
        if self.phase != RiccatiLedgerPhaseV1::Ready
            || self.pending.is_some()
            || self.history.len() >= 3
        {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        if expected != self.snapshot()
            || intent.is_zero()
            || projected_clock < self.context.clock
            || projected_clock > self.context.deadline
        {
            return Err(RiccatiLedgerErrorV1::Binding);
        }
        let mut bytes = b"hepta.mp1.riccati-paid-boundary.v1\0".to_vec();
        bytes.extend_from_slice(&expected.session_id.to_be_bytes());
        bytes.extend_from_slice(&expected.version.to_be_bytes());
        bytes.extend_from_slice(expected.joint_digest().as_array());
        bytes.extend_from_slice(self.origin.query_digest.as_array());
        bytes.extend_from_slice(self.origin.action_map.digest().as_array());
        bytes.extend_from_slice(self.origin.clock_contract_digest.as_array());
        bytes.extend_from_slice(self.origin.accounting_manifest_digest.as_array());
        bytes.extend_from_slice(self.context.dataset_digest.as_array());
        bytes.extend_from_slice(self.context.units_digest.as_array());
        bytes.extend_from_slice(&(self.context.state_id.as_str().len() as u32).to_be_bytes());
        bytes.extend_from_slice(self.context.state_id.as_str().as_bytes());
        bytes.extend_from_slice(&expected.remaining_macs.to_be_bytes());
        for n in expected.counts {
            bytes.extend_from_slice(&n.to_be_bytes());
        }
        bytes.extend_from_slice(&[self.context.clock, self.context.deadline, projected_clock]);
        bytes.extend_from_slice(&self.context.accumulated_cost_q32.raw().to_be_bytes());
        bytes.extend_from_slice(self.context.preference_digest.as_array());
        for p in self.context.preference_axes_q32 {
            bytes.extend_from_slice(&p.raw().to_be_bytes());
        }
        let info = InformationContextV1 {
            owner_epoch_digest: self.origin.owner_epoch_digest,
            intent_digest: intent,
            model_snapshot_digest: self.context.model_digest,
            information_state_digest: Digest32::of_bytes(&bytes),
            objective_digest: self.context.objective_digest,
            theta_digest: self.context.continuation_digest,
            numeric_profile_digest: counted_riccati_profile_digest_v1(),
        };
        let event = self
            .journal
            .reserve_phase(
                &info,
                InformationPhaseV1::Plan,
                self.origin.accounting_manifest_digest,
                fee_upper,
            )
            .map_err(RiccatiLedgerErrorV1::Cost)?;
        self.pending = Some(RiccatiLedgerAttemptV1 {
            intent_digest: intent,
            information_context: info,
            valuation_context: None,
            projected_evaluation_clock: projected_clock,
            plan_event: event,
            service_event: None,
            evaluation_payment: None,
            service_payment: None,
            evaluation_clock: None,
            completion: None,
            unknown_effect_receipt: None,
            work: CountedPortfolioWorkV1::default(),
            choice: None,
            effect_attempted: false,
            effect_returned: false,
            error: None,
            trial: None,
        });
        self.phase = RiccatiLedgerPhaseV1::EvaluationReserved;
        Ok(event)
    }

    /// Call only after the fixed applicable evaluation fee has really settled.
    /// Candidate construction/evaluation starts after this transition, not before.
    pub fn record_evaluation_payment(
        &mut self,
        payment: RiccatiLedgerPaymentV1,
    ) -> Result<(), RiccatiLedgerErrorV1> {
        self.record_payment(payment, InformationPhaseV1::Plan)
    }

    /// The selected task contract is non-refundable prepaid too. If the actual
    /// payment differs from the valued service fee, retain it and fence the old
    /// choice; never re-use a point table at a different cumulative cost.
    pub fn record_service_payment(
        &mut self,
        payment: RiccatiLedgerPaymentV1,
    ) -> Result<(), RiccatiLedgerErrorV1> {
        self.record_payment(payment, InformationPhaseV1::Execute)
    }

    fn record_payment(
        &mut self,
        payment: RiccatiLedgerPaymentV1,
        phase: InformationPhaseV1,
    ) -> Result<(), RiccatiLedgerErrorV1> {
        if !matches!(
            phase,
            InformationPhaseV1::Plan | InformationPhaseV1::Execute
        ) {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        let service = phase == InformationPhaseV1::Execute;
        let wanted = if service {
            RiccatiLedgerPhaseV1::ServiceReserved
        } else {
            RiccatiLedgerPhaseV1::EvaluationReserved
        };
        if self.phase != wanted {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        if payment.receipt_digest.is_zero() {
            return Err(RiccatiLedgerErrorV1::Binding);
        }
        let pending = self.pending.as_ref().ok_or(RiccatiLedgerErrorV1::Phase)?;
        let event = if service {
            pending.service_event.ok_or(RiccatiLedgerErrorV1::Phase)?
        } else {
            pending.plan_event
        };
        if payment.event_id != event
            || self.history.iter().chain(self.pending.iter()).any(|p| {
                [p.evaluation_payment, p.service_payment]
                    .iter()
                    .flatten()
                    .any(|old| old.receipt_digest == payment.receipt_digest)
            })
        {
            return Err(RiccatiLedgerErrorV1::Binding);
        }
        self.journal
            .observe(event, payment.observation)
            .map_err(RiccatiLedgerErrorV1::Cost)?;
        let pending = self.pending.as_mut().ok_or(RiccatiLedgerErrorV1::Phase)?;
        if service {
            pending.service_payment = Some(payment);
        } else {
            pending.evaluation_payment = Some(payment);
        }
        let InformationCostObservationV1::Measured(fee) = payment.observation else {
            self.paid_cost = None;
            self.block("unknown actual payment");
            return Err(RiccatiLedgerErrorV1::UnknownCost);
        };
        self.paid_cost = self.paid_cost.and_then(|old| old.checked_add(fee).ok());
        let valid =
            self.paid_cost.is_some_and(|c| c.raw() <= 4 * Q) && !self.journal.observed_overrun();
        if !valid {
            self.block("actual payment exceeds the admitted numeric/cost domain");
            return Err(RiccatiLedgerErrorV1::CostDomain);
        }
        if service {
            let pending = self.pending.as_ref().ok_or(RiccatiLedgerErrorV1::Phase)?;
            let selected = pending
                .choice
                .as_ref()
                .ok_or(RiccatiLedgerErrorV1::Phase)?
                .selected_index;
            let row = pending.work.rows[usize::from(selected)]
                .as_ref()
                .ok_or(RiccatiLedgerErrorV1::Phase)?;
            if fee != row.service.terminal_fee_q32 {
                self.block("paid task fee differs from the selected point-table fee");
                return Err(RiccatiLedgerErrorV1::CostDomain);
            }
            self.phase = RiccatiLedgerPhaseV1::ServicePaid;
        } else {
            let mut context = self.context.clone();
            context.accumulated_cost_q32 =
                self.paid_cost.ok_or(RiccatiLedgerErrorV1::UnknownCost)?;
            let pending = self.pending.as_mut().ok_or(RiccatiLedgerErrorV1::Phase)?;
            context.clock = pending.projected_evaluation_clock;
            pending.valuation_context = Some(context);
            self.phase = RiccatiLedgerPhaseV1::EvaluationPaid;
        }
        Ok(())
    }

    pub fn valuation_context(&self) -> Result<&CountedPortfolioContextV1, RiccatiLedgerErrorV1> {
        if self.phase != RiccatiLedgerPhaseV1::EvaluationPaid {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        self.pending
            .as_ref()
            .and_then(|p| p.valuation_context.as_ref())
            .ok_or(RiccatiLedgerErrorV1::Phase)
    }

    /// P and the continuation declaration may change only at a completed,
    /// observable decision boundary. The entire episode's P is not frozen.
    pub fn update_preference(
        &mut self,
        expected: ModalityPortfolioSnapshotV1,
        preference_digest: Digest32,
        axes: [FixedQ32; 2],
        continuation_digest: Digest32,
    ) -> Result<(), RiccatiLedgerErrorV1> {
        if self.preference_source.is_some() {
            return Err(RiccatiLedgerErrorV1::RequiresAuthorizedPreference);
        }
        if self.phase != RiccatiLedgerPhaseV1::Ready || self.pending.is_some() {
            return Err(RiccatiLedgerErrorV1::Phase);
        }
        if expected != self.snapshot()
            || preference_digest.is_zero()
            || continuation_digest.is_zero()
            || axes.iter().any(|p| !(-Q..=Q).contains(&p.raw()))
        {
            return Err(RiccatiLedgerErrorV1::Binding);
        }
        self.context.preference_digest = preference_digest;
        self.context.preference_axes_q32 = axes;
        self.context.continuation_digest = continuation_digest;
        Ok(())
    }

    pub(super) fn block(&mut self, message: &str) {
        self.phase = RiccatiLedgerPhaseV1::Blocked;
        if let Some(p) = self.pending.as_mut() {
            p.error
                .get_or_insert_with(|| message.chars().take(/*n*/ 512).collect());
        }
    }
}
