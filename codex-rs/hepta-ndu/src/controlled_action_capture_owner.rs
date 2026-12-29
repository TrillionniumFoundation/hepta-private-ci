use super::*;
use crate::CohortFrozenSourceV2;
use crate::EpisodeCohortV2;
use crate::InformationCostJournalV1;
use crate::InformationCostObservationV1;
use crate::InformationPhaseV1;
use crate::episode_work::EpisodeWorkAccountV1;

#[path = "controlled_action_capture_cohort.rs"]
mod cohort;

/// One live pending owner. The journal and clock remain exclusively/immutably
/// borrowed. No constructor accepts a detached completion or clock report.
#[derive(Debug)]
pub struct ControlledActionCaptureOwnerV1<'a> {
    counter: EpisodeCounter,
    clock: &'a ControlledCaptureClockV1,
    journal: &'a mut InformationCostJournalV1,
    contract: &'a ControlledCaptureContractV1,
    initial_cost: FixedQ32,
    service_cost: Option<FixedQ32>,
    progress: ControlledCaptureProgressV1,
    cohort: Option<EpisodeCohortV2>,
}
struct Guard<'a, 'b> {
    owner: &'a mut ControlledActionCaptureOwnerV1<'b>,
    returned: bool,
}
impl Drop for Guard<'_, '_> {
    fn drop(&mut self) {
        if !self.returned {
            self.owner.progress.unwound = true;
            if self.owner.progress.clock_prepaid && self.owner.progress.end_ns.is_none() {
                self.owner.observe_end(ControlledCaptureClockV1::elapsed_ns);
            }
            self.owner.fail(ControlledCaptureErrorV1::Unwound);
            self.owner.progress.in_flight = false;
        }
    }
}
impl<'a> ControlledActionCaptureOwnerV1<'a> {
    pub fn new(
        account: &EpisodeWorkAccountV1,
        clock: &'a ControlledCaptureClockV1,
        journal: &'a mut InformationCostJournalV1,
        contract: &'a ControlledCaptureContractV1,
    ) -> Result<Self, ControlledCaptureErrorV1> {
        let counter = account.counter().map_err(ControlledCaptureErrorV1::Work)?;
        let charged = counter.spent();
        let mut owner = Self {
            counter,
            clock,
            journal,
            contract,
            initial_cost: FixedQ32::ZERO,
            progress: ControlledCaptureProgressV1 {
                charged,
                ..Default::default()
            },
            cohort: None,
            service_cost: None,
        };
        owner.operation(|owner| {
            owner.charge(SETUP_WORK)?;
            let c = owner.contract;
            c.information
                .digest()
                .map_err(ControlledCaptureErrorV1::Journal)?;
            if c.input_digest.is_zero()
                || c.accounting_manifest.is_zero()
                || c.origin.dataset().is_zero()
                || c.origin.terminal_assessor().is_zero()
                || c.information.numeric_profile_digest
                    != controlled_capture_numeric_profile_digest_v1()
                || c.origin.model_revision() != c.information.model_snapshot_digest
                || c.origin.disclosure() != controlled_capture_disclosure_digest_v1()
                || c.origin.units() != owner.clock.units_digest(c.accounting_manifest)
                || c.deadline == 0
                || c.deadline > crate::RICCATI_MAX_CLOCK_V1
                || !(0..=4 * Q).contains(&c.fee_upper.raw())
            {
                return Err(ControlledCaptureErrorV1::Binding);
            }
            owner.initial_cost = owner
                .journal
                .observed_total()
                .map_err(ControlledCaptureErrorV1::Journal)?
                .ok_or(ControlledCaptureErrorV1::Payment)?;
            if !(0..=4 * Q).contains(&owner.initial_cost.raw()) {
                return Err(ControlledCaptureErrorV1::Payment);
            }
            Ok(())
        })?;
        Ok(owner)
    }
    pub fn initial_paid_cost(&self) -> FixedQ32 {
        self.initial_cost
    }
    pub fn service_start_cost(&self) -> Option<FixedQ32> {
        self.service_cost
    }
    pub fn progress(&self) -> &ControlledCaptureProgressV1 {
        &self.progress
    }
    pub fn local_spent_units(&self) -> u64 {
        self.counter.spent()
    }
    pub fn work_snapshot(&self) -> crate::EpisodeWorkSnapshotV1 {
        self.counter.account().snapshot()
    }
    pub fn journal(&self) -> &InformationCostJournalV1 {
        self.journal
    }
    /// Retained evidence only. A later account failure does not erase bytes.
    pub fn retained_source(&self) -> Option<&CohortFrozenSourceV2> {
        self.cohort
            .as_ref()
            .and_then(EpisodeCohortV2::retained_source)
    }
    fn charge(&mut self, units: u64) -> Result<(), ControlledCaptureErrorV1> {
        ControlledCaptureWorkV1 {
            counter: &mut self.counter,
            charged: &mut self.progress.charged,
            first_error: &mut self.progress.first_error,
        }
        .charge(units)
    }
    fn fail(&mut self, error: ControlledCaptureErrorV1) {
        let first = self
            .counter
            .account()
            .snapshot()
            .first_failure
            .map(ControlledCaptureErrorV1::Work)
            .unwrap_or(error);
        self.progress.first_error.get_or_insert(first);
        if let Some(event) = self.progress.reservation {
            let pending = self.journal.entries().any(|entry| {
                entry.event_id == event
                    && entry.observation == InformationCostObservationV1::Pending
            });
            if pending
                && let Err(cleanup) = self
                    .journal
                    .observe(event, InformationCostObservationV1::Unknown)
            {
                self.progress.cleanup_error.get_or_insert(cleanup);
            }
        }
        self.counter.reject(EpisodeWorkFailureV1::Consumer(
            "controlled action capture failed",
        ));
    }
    fn operation(
        &mut self,
        body: impl FnOnce(&mut Self) -> Result<(), ControlledCaptureErrorV1>,
    ) -> Result<(), ControlledCaptureErrorV1> {
        if let Some(error) = self.progress.first_error {
            return Err(error);
        }
        self.progress.in_flight = true;
        let mut guard = Guard {
            owner: self,
            returned: false,
        };
        let result = body(&mut *guard.owner);
        guard.returned = true;
        guard.owner.progress.in_flight = false;
        let result = match guard.owner.progress.first_error {
            Some(error) => Err(error),
            None => result,
        };
        if let Err(error) = result {
            guard.owner.fail(error);
            return Err(guard.owner.progress.first_error.unwrap_or(error));
        }
        result
    }
    fn observe_end(
        &mut self,
        mut read: impl FnMut(&ControlledCaptureClockV1) -> Result<u64, ControlledCaptureErrorV1>,
    ) {
        let result = read(self.clock).and_then(|ns| {
            self.progress.end_ns = Some(ns);
            self.progress.end_tick = Some(self.clock.tick(ns)?);
            Ok(())
        });
        if let Err(error) = result {
            self.progress.clock_error.get_or_insert(error);
        }
    }
    pub fn execute(
        &mut self,
        port: &mut impl ControlledCapturePortV1,
    ) -> Result<(), ControlledCaptureErrorV1> {
        self.execute_observing(port, ControlledCaptureClockV1::elapsed_ns)
    }
    // Module-private deterministic observations for structural tests. The public
    // entry always uses its own live Instant; no caller supplies timestamps.
    pub(super) fn execute_observing(
        &mut self,
        port: &mut impl ControlledCapturePortV1,
        mut read: impl FnMut(&ControlledCaptureClockV1) -> Result<u64, ControlledCaptureErrorV1>,
    ) -> Result<(), ControlledCaptureErrorV1> {
        if let Some(error) = self.progress.first_error {
            return Err(error);
        }
        if self.progress.used {
            return Err(ControlledCaptureErrorV1::Phase);
        }
        self.progress.used = true;
        self.operation(|owner| {
            owner.charge(CLOCK_WORK)?;
            owner.progress.clock_prepaid = true;
            let request = read(owner.clock)?;
            owner.progress.request_ns = Some(request);
            if owner.clock.tick(request)? >= owner.contract.deadline {
                return Err(ControlledCaptureErrorV1::Clock);
            }
            let primary = (|| {
                owner.run_payment(port, &mut read)?;
                let start = read(owner.clock)?;
                owner.progress.start_ns = Some(start);
                let tick = owner.clock.tick(start)?;
                owner.progress.start_tick = Some(tick);
                let paid_at = owner
                    .progress
                    .prepay_end_ns
                    .ok_or(ControlledCaptureErrorV1::Clock)?;
                if start < paid_at || tick >= owner.contract.deadline {
                    return Err(ControlledCaptureErrorV1::Clock);
                }
                owner.run_port(port)
            })();
            owner.observe_end(&mut read);
            primary?;
            if let Some(error) = owner.progress.clock_error {
                return Err(error);
            }
            let start = owner
                .progress
                .start_ns
                .ok_or(ControlledCaptureErrorV1::Clock)?;
            let tick = owner
                .progress
                .start_tick
                .ok_or(ControlledCaptureErrorV1::Clock)?;
            let end = owner
                .progress
                .end_ns
                .ok_or(ControlledCaptureErrorV1::Clock)?;
            let end_tick = owner
                .progress
                .end_tick
                .ok_or(ControlledCaptureErrorV1::Clock)?;
            if end < start || end_tick <= tick || end_tick > owner.contract.deadline {
                return Err(ControlledCaptureErrorV1::Clock);
            }
            owner.charge(/*units*/ 0)
        })
    }
    fn run_payment(
        &mut self,
        port: &mut impl ControlledCapturePortV1,
        read: &mut impl FnMut(&ControlledCaptureClockV1) -> Result<u64, ControlledCaptureErrorV1>,
    ) -> Result<(), ControlledCaptureErrorV1> {
        self.charge(/*units*/ 1_024)?;
        let event = self
            .journal
            .reserve_phase(
                &self.contract.information,
                InformationPhaseV1::Execute,
                self.contract.accounting_manifest,
                self.contract.fee_upper,
            )
            .map_err(ControlledCaptureErrorV1::Journal)?;
        self.progress.reservation = Some(event);
        self.charge(CALL_WORK)?;
        let start = read(self.clock)?;
        self.progress.prepay_start_ns = Some(start);
        if start
            < self
                .progress
                .request_ns
                .ok_or(ControlledCaptureErrorV1::Clock)?
            || self.clock.tick(start)? >= self.contract.deadline
        {
            return Err(ControlledCaptureErrorV1::Clock);
        }
        let payment = {
            let mut work = ControlledCaptureWorkV1 {
                counter: &mut self.counter,
                charged: &mut self.progress.charged,
                first_error: &mut self.progress.first_error,
            };
            port.prepay(self.contract, &mut work)
        };
        match payment {
            Ok(payment) => {
                self.progress.payment = Some(payment);
                if let Err(error) = self.journal.observe(
                    event,
                    InformationCostObservationV1::Measured(payment.paid_fee),
                ) {
                    self.progress.observation_error = Some(error);
                }
            }
            Err(error) => self.progress.payment_error = Some(error),
        }
        // Retain the actual callback result before observing or rejecting its
        // completion clock. An unknown or panicking fee is never imputed zero.
        let ended = read(self.clock);
        if let Ok(end) = ended {
            self.progress.prepay_end_ns = Some(end);
        }
        if let Err(error) = ended {
            self.progress.clock_error.get_or_insert(error);
        }
        self.charge(/*units*/ 0)?;
        if let Some(error) = self.progress.observation_error {
            return Err(ControlledCaptureErrorV1::Journal(error));
        }
        let payment = payment.map_err(ControlledCaptureErrorV1::Port)?;
        if payment.receipt_digest.is_zero()
            || self.journal.observed_overrun()
            || !(0..=self.contract.fee_upper.raw()).contains(&payment.paid_fee.raw())
        {
            return Err(ControlledCaptureErrorV1::Payment);
        }
        let end = ended?;
        if end < start {
            return Err(ControlledCaptureErrorV1::Clock);
        }
        let total = self
            .journal
            .observed_total()
            .map_err(ControlledCaptureErrorV1::Journal)?
            .ok_or(ControlledCaptureErrorV1::Payment)?;
        if !(0..=4 * Q).contains(&total.raw()) {
            return Err(ControlledCaptureErrorV1::Payment);
        }
        self.service_cost = Some(total);
        self.charge(/*units*/ 0)
    }
    fn run_port(
        &mut self,
        port: &mut impl ControlledCapturePortV1,
    ) -> Result<(), ControlledCaptureErrorV1> {
        self.charge(CONTROLLED_CAPTURE_MAX_OUTPUT_BYTES_V1 as u64 + CALL_WORK)?;
        self.progress
            .output
            .reserve_exact(CONTROLLED_CAPTURE_MAX_OUTPUT_BYTES_V1);
        let produced = {
            let mut output = ControlledCaptureOutputV1 {
                work: ControlledCaptureWorkV1 {
                    counter: &mut self.counter,
                    charged: &mut self.progress.charged,
                    first_error: &mut self.progress.first_error,
                },
                output: &mut self.progress.output,
            };
            port.produce(self.contract, &mut output)
        };
        match produced {
            Ok(value) => self.progress.produced = Some(value),
            Err(error) => self.progress.produce_error = Some(error),
        }
        self.charge(/*units*/ 0)?;
        if let Some(error) = self.progress.produce_error {
            return Err(ControlledCaptureErrorV1::Port(error));
        }
        let produced = self
            .progress
            .produced
            .as_ref()
            .ok_or(ControlledCaptureErrorV1::Phase)?;
        if produced.input_digest != self.contract.input_digest
            || produced.model_revision != self.contract.origin.model_revision()
            || produced.disclosure != CohortObservationProfileV2::CompletionOrSurvivalOnly
            || !(-Q..=Q).contains(&produced.outcome.raw())
        {
            return Err(ControlledCaptureErrorV1::Binding);
        }
        if self.progress.output.is_empty() {
            return Err(ControlledCaptureErrorV1::Shape);
        }
        self.charge(self.progress.output.len() as u64)?;
        let output_digest = Digest32::of_bytes(&self.progress.output);
        self.progress.output_digest = Some(output_digest);
        if self.contract.action == ControlledImageActionV1::StopEmit
            && output_digest != self.contract.input_digest
        {
            return Err(ControlledCaptureErrorV1::OutputBinding);
        }
        self.charge(CALL_WORK)?;
        let acknowledgement = {
            let mut work = ControlledCaptureWorkV1 {
                counter: &mut self.counter,
                charged: &mut self.progress.charged,
                first_error: &mut self.progress.first_error,
            };
            port.acknowledge(self.contract, &self.progress.output, &mut work)
        };
        match acknowledgement {
            Ok(ack) => self.progress.acknowledgement = Some(ack),
            Err(error) => self.progress.ack_error = Some(error),
        }
        self.charge(/*units*/ 0)?;
        let ack = acknowledgement.map_err(ControlledCaptureErrorV1::Port)?;
        if ack.receipt_digest.is_zero() || ack.output_digest != output_digest {
            return Err(ControlledCaptureErrorV1::AckBinding);
        }
        self.charge(/*units*/ 0)
    }
}
