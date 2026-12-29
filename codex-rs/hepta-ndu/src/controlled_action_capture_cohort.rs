//! Only the committed service AFTER real prepayment is converted here.
//! C0 already includes the payment; the Done fee is exactly zero. The retained
//! request/payment prefix is not claimed to be this conditional action's value.

use super::*;
use crate::CohortCompletionInputV2;
use crate::CohortContextInputV2;
use crate::CohortPreparationV2;
use crate::CohortPublicBindingsInputV2;
use crate::CohortPublicFieldInputV2;
use crate::CohortRecordInputV2;
use crate::CohortSourceInputV2;
use codex_hepta_types::Digest32Builder;

const CONVERSION_WORK: u64 = 8_192;

impl ControlledActionCaptureOwnerV1<'_> {
    pub fn post_payment_work_units(&self) -> Option<u64> {
        self.cohort.as_ref().map(EpisodeCohortV2::local_spent_units)
    }
    pub fn post_payment_preparation(&self) -> Option<&CohortPreparationV2> {
        self.cohort.as_ref().map(EpisodeCohortV2::preparation)
    }
    /// Freeze one completed post-payment observation under the SAME episode.
    /// The original source remains synthetic/DENY_ALL: neither this singleton
    /// nor its hashes identify a physical law or a globally compared action.
    /// Missing live start/end, payment or output ACK cannot create this source.
    pub fn prepare_post_payment_cohort(
        &mut self,
    ) -> Result<&CohortFrozenSourceV2, ControlledCaptureErrorV1> {
        if let Some(error) = self.progress.first_error {
            return Err(error);
        }
        if self.cohort.is_some() {
            return Err(ControlledCaptureErrorV1::Phase);
        }
        self.operation(|owner| {
            owner.charge(CONVERSION_WORK)?;
            let input = owner.post_payment_input()?;
            let cohort = EpisodeCohortV2::new(owner.counter.account())
                .map_err(ControlledCaptureErrorV1::Cohort)?;
            // Preserve the handle before calling the original preparation, so
            // its received rows/canonical prefix survive any later failure.
            owner.cohort = Some(cohort);
            let source = owner
                .cohort
                .as_mut()
                .ok_or(ControlledCaptureErrorV1::Phase)?
                .prepare(&input)
                .map_err(ControlledCaptureErrorV1::Cohort)?;
            owner.progress.source_digest = Some(source.digest());
            owner.charge(/*units*/ 0)
        })?;
        self.retained_source()
            .ok_or(ControlledCaptureErrorV1::Phase)
    }

    fn post_payment_input(&self) -> Result<CohortSourceInputV2, ControlledCaptureErrorV1> {
        let p = &self.progress;
        if !p.used || p.first_error.is_some() {
            return Err(ControlledCaptureErrorV1::Phase);
        }
        let request = p.request_ns.ok_or(ControlledCaptureErrorV1::Clock)?;
        let pay_start = p.prepay_start_ns.ok_or(ControlledCaptureErrorV1::Clock)?;
        let pay_end = p.prepay_end_ns.ok_or(ControlledCaptureErrorV1::Clock)?;
        let start = p.start_ns.ok_or(ControlledCaptureErrorV1::Clock)?;
        let end = p.end_ns.ok_or(ControlledCaptureErrorV1::Clock)?;
        let start_tick = p.start_tick.ok_or(ControlledCaptureErrorV1::Clock)?;
        let end_tick = p.end_tick.ok_or(ControlledCaptureErrorV1::Clock)?;
        if !(request <= pay_start && pay_start <= pay_end && pay_end <= start && start <= end)
            || end_tick <= start_tick
            || end_tick > self.contract.deadline
        {
            return Err(ControlledCaptureErrorV1::Clock);
        }
        let reservation = p.reservation.ok_or(ControlledCaptureErrorV1::Phase)?;
        let payment = p.payment.ok_or(ControlledCaptureErrorV1::Payment)?;
        let produced = p.produced.as_ref().ok_or(ControlledCaptureErrorV1::Phase)?;
        let ack = p
            .acknowledgement
            .ok_or(ControlledCaptureErrorV1::AckBinding)?;
        let output = p
            .output_digest
            .ok_or(ControlledCaptureErrorV1::OutputBinding)?;
        let cost = self.service_cost.ok_or(ControlledCaptureErrorV1::Payment)?;
        let current = self
            .journal
            .observed_total()
            .map_err(ControlledCaptureErrorV1::Journal)?;
        if current != Some(cost) || ack.output_digest != output {
            return Err(ControlledCaptureErrorV1::Binding);
        }
        let state = StableId::new(self.contract.public_context.id())
            .map_err(|_| ControlledCaptureErrorV1::Binding)?;
        let action = StableId::new(self.contract.action.id())
            .map_err(|_| ControlledCaptureErrorV1::Binding)?;
        // Retain the complete declared tick-event prefix, not only its final
        // clock/cost. Different public prepay completion times can change law.
        let prefix_ticks = [
            self.clock.tick(request)?,
            self.clock.tick(pay_start)?,
            self.clock.tick(pay_end)?,
            start_tick,
        ];
        let public = CohortPublicBindingsInputV2::new(
            Digest32::of_parts(&[
                b"hepta.ndu.controlled-capture.post-payment-information.v1\0",
                self.contract
                    .information
                    .information_state_digest
                    .as_array(),
                &cost.raw().to_be_bytes(),
                &payment.paid_fee.raw().to_be_bytes(),
                &prefix_ticks,
            ]),
            reservation,
            Digest32::of_parts(&[
                b"hepta.ndu.controlled-capture.committed-action-only.v1\0",
                self.contract.action.id().as_bytes(),
            ]),
            Digest32::of_bytes(b"hepta.ndu.controlled-capture.fixed-P-zero.v1\0"),
        );
        let context = CohortContextInputV2::new(
            state.clone(),
            action.clone(),
            public,
            start_tick,
            self.contract.deadline,
            cost,
            [FixedQ32::ZERO; 2],
        );
        let completion = CohortCompletionInputV2::Complete {
            duration: end_tick - start_tick,
            mark: CohortPublicFieldInputV2::Public(
                StableId::new("controlled-image.output-acked")
                    .map_err(|_| ControlledCaptureErrorV1::Binding)?,
            ),
            public_next_state: CohortPublicFieldInputV2::Public(
                StableId::new("controlled-image.done")
                    .map_err(|_| ControlledCaptureErrorV1::Binding)?,
            ),
            paid_fee: CohortPublicFieldInputV2::Public(FixedQ32::ZERO),
        };
        let mut evidence = Digest32Builder::default();
        evidence.update(b"hepta.ndu.controlled-capture.actual-prefix.v1\0");
        for digest in [
            self.contract
                .information
                .digest()
                .map_err(ControlledCaptureErrorV1::Journal)?,
            self.contract.accounting_manifest,
            self.contract.input_digest,
            self.contract.origin.model_revision(),
            reservation,
            payment.receipt_digest,
            output,
            ack.receipt_digest,
        ] {
            evidence.update(digest.as_array());
        }
        for number in [
            request,
            pay_start,
            pay_end,
            start,
            end,
            self.clock.quantum_ns(),
        ] {
            evidence.update(&number.to_be_bytes());
        }
        for number in [
            self.initial_cost.raw(),
            cost.raw(),
            payment.paid_fee.raw(),
            produced.outcome.raw(),
        ] {
            evidence.update(&number.to_be_bytes());
        }
        for id in [&self.contract.sample_id, &produced.private_next_state] {
            evidence.update(&(id.as_str().len() as u32).to_be_bytes());
            evidence.update(id.as_str().as_bytes());
        }
        let record = CohortRecordInputV2::new(
            self.contract.sample_id.clone(),
            evidence.finish(),
            state,
            action,
            produced.private_next_state.clone(),
            produced.outcome,
            completion,
        );
        Ok(CohortSourceInputV2::new(
            self.contract.origin.clone(),
            context,
            CohortObservationProfileV2::CompletionOrSurvivalOnly,
            vec![record],
        ))
    }
}
