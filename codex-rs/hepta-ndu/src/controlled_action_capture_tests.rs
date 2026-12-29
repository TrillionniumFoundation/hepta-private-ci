use pretty_assertions::assert_eq;

use super::*;
use crate::CohortCompletionInputV2;
use crate::CohortPublicFieldInputV2;
use crate::EpisodeWorkAccountV1;
use crate::InformationCostJournalV1;
use crate::InformationCostObservationV1;
use crate::InformationPhaseV1;
use codex_hepta_bellman_operator::WorkCancellationV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_types::AuthorityPosture;

pub(super) fn digest(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
pub(super) fn id(text: &str) -> StableId {
    StableId::new(text).unwrap()
}

pub(super) struct Fixture {
    pub account: EpisodeWorkAccountV1,
    pub cancel: WorkCancellationV1,
    pub clock: ControlledCaptureClockV1,
    pub journal: InformationCostJournalV1,
    pub contract: ControlledCaptureContractV1,
}
impl Fixture {
    pub fn new(action: ControlledImageActionV1, limit: u64) -> Self {
        let (control, cancel) = WorkControlV1::new(/*max_duration_millis*/ 10_000, limit).unwrap();
        let account = EpisodeWorkAccountV1::new(control);
        let clock = ControlledCaptureClockV1::new(/*quantum_ns*/ 1_000).unwrap();
        let accounting = digest("cost-units");
        let information = InformationContextV1 {
            owner_epoch_digest: digest("epoch"),
            intent_digest: digest("intent"),
            model_snapshot_digest: digest("model-revision"),
            information_state_digest: digest("initial-public-history"),
            objective_digest: digest("frozen-task-objective"),
            theta_digest: digest("theta"),
            numeric_profile_digest: controlled_capture_numeric_profile_digest_v1(),
        };
        let mut journal = InformationCostJournalV1::new(
            information.owner_epoch_digest,
            accounting,
            FixedQ32::from_raw(4 * Q),
        )
        .unwrap();
        // Existing paid setup is fixture input, not an uncharged operation in
        // the capture. The capture must carry this C0 into its service.
        let prior = journal
            .reserve_phase(
                &information,
                InformationPhaseV1::Build,
                accounting,
                FixedQ32::from_raw(Q / 8),
            )
            .unwrap();
        journal
            .observe(
                prior,
                InformationCostObservationV1::Measured(FixedQ32::from_raw(Q / 8)),
            )
            .unwrap();
        let origin = CohortOriginInputV2::new(
            id("capture-source"),
            id("frozen-model"),
            digest("image-group"),
            information.model_snapshot_digest,
            controlled_capture_disclosure_digest_v1(),
            clock.units_digest(accounting),
            digest("independent-terminal-assessor"),
        );
        let contract = ControlledCaptureContractV1 {
            origin,
            information,
            accounting_manifest: accounting,
            public_context: ControlledImageContextV1::Low,
            sample_id: id("capture-1"),
            action,
            input_digest: digest("draft-output"),
            fee_upper: FixedQ32::from_raw(Q / 4),
            deadline: 3,
        };
        Self {
            account,
            cancel,
            clock,
            journal,
            contract,
        }
    }
    pub fn owner(&mut self) -> ControlledActionCaptureOwnerV1<'_> {
        ControlledActionCaptureOwnerV1::new(
            &self.account,
            &self.clock,
            &mut self.journal,
            &self.contract,
        )
        .unwrap()
    }
}

#[derive(Clone, Copy)]
pub(super) enum ProduceMode {
    Normal,
    UnknownAfterPrefix,
    PanicAfterPrefix,
    WorkErrorThenPanic,
}
pub(super) struct Port {
    pub calls: [usize; 3],
    pub payment: Result<ControlledCapturePaymentV1, ControlledCapturePortErrorV1>,
    pub produced: ControlledCaptureProducedV1,
    pub bytes: Vec<u8>,
    pub mode: ProduceMode,
    pub cancel_before_output: Option<WorkCancellationV1>,
    pub whole_append: bool,
    pub wrong_ack: bool,
    pub panic_prepay: bool,
    pub reject_on_ack: Option<EpisodeWorkAccountV1>,
}
impl Port {
    pub fn new(contract: &ControlledCaptureContractV1, bytes: &[u8]) -> Self {
        Self {
            calls: [0; 3],
            payment: Ok(ControlledCapturePaymentV1 {
                receipt_digest: digest("real-test-payment-return"),
                paid_fee: FixedQ32::from_raw(Q / 4),
            }),
            produced: ControlledCaptureProducedV1 {
                input_digest: contract.input_digest,
                model_revision: contract.origin.model_revision(),
                private_next_state: id("private-next-a"),
                outcome: FixedQ32::ZERO,
                disclosure: CohortObservationProfileV2::CompletionOrSurvivalOnly,
            },
            bytes: bytes.to_vec(),
            mode: ProduceMode::Normal,
            cancel_before_output: None,
            whole_append: false,
            wrong_ack: false,
            panic_prepay: false,
            reject_on_ack: None,
        }
    }
}
impl ControlledCapturePortV1 for Port {
    fn prepay(
        &mut self,
        _: &ControlledCaptureContractV1,
        work: &mut ControlledCaptureWorkV1<'_>,
    ) -> Result<ControlledCapturePaymentV1, ControlledCapturePortErrorV1> {
        self.calls[0] += 1;
        work.charge(/*units*/ 13)
            .map_err(|_| ControlledCapturePortErrorV1::Failed)?;
        if self.panic_prepay {
            panic!("injected prepay callback panic");
        }
        self.payment
    }
    fn produce(
        &mut self,
        _: &ControlledCaptureContractV1,
        output: &mut ControlledCaptureOutputV1<'_>,
    ) -> Result<ControlledCaptureProducedV1, ControlledCapturePortErrorV1> {
        self.calls[1] += 1;
        output
            .charge(/*units*/ 77)
            .map_err(|_| ControlledCapturePortErrorV1::Failed)?;
        if let Some(cancel) = &self.cancel_before_output {
            cancel.cancel();
        }
        if self.whole_append {
            output
                .append(&self.bytes)
                .map_err(|_| ControlledCapturePortErrorV1::Failed)?;
        } else {
            let middle = self.bytes.len() / 2;
            output
                .append(&self.bytes[..middle])
                .map_err(|_| ControlledCapturePortErrorV1::Failed)?;
            match self.mode {
                ProduceMode::UnknownAfterPrefix => {
                    return Err(ControlledCapturePortErrorV1::Unknown);
                }
                ProduceMode::PanicAfterPrefix => panic!("injected output callback panic"),
                ProduceMode::WorkErrorThenPanic => {
                    let _ = output.charge(u64::MAX);
                    panic!("injected panic after original work rejection");
                }
                ProduceMode::Normal => {}
            }
            output
                .append(&self.bytes[middle..])
                .map_err(|_| ControlledCapturePortErrorV1::Failed)?;
        }
        Ok(self.produced.clone())
    }
    fn acknowledge(
        &mut self,
        _: &ControlledCaptureContractV1,
        output: &[u8],
        work: &mut ControlledCaptureWorkV1<'_>,
    ) -> Result<ControlledCaptureAckV1, ControlledCapturePortErrorV1> {
        self.calls[2] += 1;
        work.charge(/*units*/ 11)
            .map_err(|_| ControlledCapturePortErrorV1::Failed)?;
        if let Some(account) = &self.reject_on_ack {
            account.reject(EpisodeWorkFailureV1::Consumer(
                "independent scope failed during ACK",
            ));
        }
        Ok(ControlledCaptureAckV1 {
            receipt_digest: digest("output-ack"),
            output_digest: if self.wrong_ack {
                digest("wrong-output")
            } else {
                Digest32::of_bytes(output)
            },
        })
    }
}

/// Private clock seam only; the caller cannot access it through the crate API.
/// These structural regressions do not claim a physical clock/model run.
pub(super) fn execute_at(
    owner: &mut ControlledActionCaptureOwnerV1<'_>,
    port: &mut Port,
    times: &[u64],
) -> Result<(), ControlledCaptureErrorV1> {
    let mut times = times.iter();
    owner.execute_observing(port, |_| {
        times.next().copied().ok_or(ControlledCaptureErrorV1::Clock)
    })
}
pub(super) const TIMES: [u64; 5] = [0, 100, 300, 1_000, 2_000];

#[test]
fn stop_post_payment_admission_preserves_prefix_and_charges_fee_once() {
    let mut f = Fixture::new(
        ControlledImageActionV1::StopEmit,
        /*limit*/ 200_000_000,
    );
    let account = f.account.clone();
    let mut port = Port::new(&f.contract, b"draft-output");
    let mut owner = f.owner();
    execute_at(&mut owner, &mut port, &TIMES).unwrap();
    assert_eq!(port.calls, [1, 1, 1]);
    assert_eq!(owner.initial_paid_cost(), FixedQ32::from_raw(Q / 8));
    assert_eq!(
        owner.service_start_cost(),
        Some(FixedQ32::from_raw(3 * Q / 8))
    );
    assert_eq!(owner.progress().request_nanoseconds(), Some(0));
    assert_eq!(
        owner.progress().prepay_nanoseconds(),
        (Some(100), Some(300))
    );
    assert_eq!(
        owner.progress().raw_nanoseconds(),
        (Some(1_000), Some(2_000))
    );
    {
        let source = owner.prepare_post_payment_cohort().unwrap();
        assert_eq!(source.sample_count(), 1);
        assert_eq!(source.context().start_clock(), 1);
        assert_eq!(
            source.context().accumulated_cost(),
            FixedQ32::from_raw(3 * Q / 8)
        );
        assert_eq!(source.context().held_preference(), [FixedQ32::ZERO; 2]);
        assert_eq!(
            source.context().action_id().as_str(),
            "controlled-image.stop-emit.v1"
        );
        assert!(source.synthetic());
        assert_eq!(source.authority(), AuthorityPosture::DENY_ALL);
        assert_eq!(
            source.records()[0].completion(),
            &CohortCompletionInputV2::Complete {
                duration: 1,
                mark: CohortPublicFieldInputV2::Public(id("controlled-image.output-acked")),
                public_next_state: CohortPublicFieldInputV2::Public(id("controlled-image.done")),
                paid_fee: CohortPublicFieldInputV2::Public(FixedQ32::ZERO),
            }
        );
        assert_eq!(source.records()[0].outcome(), FixedQ32::ZERO);
    }
    assert_eq!(account.snapshot().issued_counters, 2);
    assert_eq!(
        account.snapshot().spent_units,
        owner.local_spent_units() + owner.post_payment_work_units().unwrap()
    );
    assert_eq!(
        owner.progress().charged_work_units(),
        owner.local_spent_units()
    );
    let spent = account.snapshot().spent_units;
    assert_eq!(
        owner.prepare_post_payment_cohort().unwrap_err(),
        ControlledCaptureErrorV1::Phase
    );
    assert_eq!(
        execute_at(&mut owner, &mut port, &TIMES),
        Err(ControlledCaptureErrorV1::Phase)
    );
    assert_eq!(account.snapshot().spent_units, spent);
    assert_eq!(port.calls, [1, 1, 1]);
}
#[test]
fn refine_uses_full_input_binding_without_promising_quality_improvement() {
    let mut f = Fixture::new(
        ControlledImageActionV1::RefineFullEmit,
        /*limit*/ 200_000_000,
    );
    f.contract.input_digest = digest("full-image-input");
    f.contract.public_context = ControlledImageContextV1::High;
    let mut port = Port::new(&f.contract, b"draft-output");
    let mut owner = f.owner();
    execute_at(&mut owner, &mut port, &[0, 100, 300, 1_000, 3_000]).unwrap();
    let source = owner.prepare_post_payment_cohort().unwrap();
    assert_eq!(
        source.context().action_id().as_str(),
        "controlled-image.refine-full-emit.v1"
    );
    assert_eq!(
        source.context().state_id().as_str(),
        "controlled-image.high"
    );
    assert_eq!(
        source.records()[0].private_join_next_state().as_str(),
        "private-next-a"
    );
    assert_eq!(
        source.records()[0].completion(),
        &CohortCompletionInputV2::Complete {
            duration: 2,
            mark: CohortPublicFieldInputV2::Public(id("controlled-image.output-acked")),
            public_next_state: CohortPublicFieldInputV2::Public(id("controlled-image.done")),
            paid_fee: CohortPublicFieldInputV2::Public(FixedQ32::ZERO),
        }
    );
    assert_eq!(owner.progress().output_prefix(), b"draft-output");
    assert_ne!(
        owner.progress().output_digest(),
        Some(digest("full-image-input"))
    );
}

#[test]
fn private_sample_outcome_and_join_state_do_not_create_public_control_keys() {
    let mut observations = Vec::new();
    for (sample, hidden, outcome) in [("sample-a", "hidden-a", -Q), ("sample-b", "hidden-b", Q)] {
        let mut f = Fixture::new(
            ControlledImageActionV1::RefineFullEmit,
            /*limit*/ 200_000_000,
        );
        f.contract.sample_id = id(sample);
        let mut port = Port::new(&f.contract, b"draft-output");
        port.produced.private_next_state = id(hidden);
        port.produced.outcome = FixedQ32::from_raw(outcome);
        let mut owner = f.owner();
        execute_at(&mut owner, &mut port, &TIMES).unwrap();
        let source = owner.prepare_post_payment_cohort().unwrap();
        observations.push((
            source.context().clone(),
            source.records()[0].completion().clone(),
            source.records()[0].evidence(),
        ));
    }
    assert_eq!(observations[0].0, observations[1].0);
    assert_eq!(observations[0].1, observations[1].1);
    assert_ne!(observations[0].2, observations[1].2);
}

#[test]
fn completed_captures_keep_the_shared_episode_sum_without_counter_reset() {
    let mut first = Fixture::new(
        ControlledImageActionV1::StopEmit,
        /*limit*/ 200_000_000,
    );
    let account = first.account.clone();
    let mut port = Port::new(&first.contract, b"draft-output");
    let first_spent = {
        let mut owner = first.owner();
        execute_at(&mut owner, &mut port, &TIMES).unwrap();
        owner.prepare_post_payment_cohort().unwrap();
        owner.local_spent_units() + owner.post_payment_work_units().unwrap()
    };
    let mut second = Fixture::new(
        ControlledImageActionV1::RefineFullEmit,
        /*limit*/ 200_000_000,
    );
    second.account = account.clone();
    second.contract.information.intent_digest = digest("second-intent");
    second.contract.sample_id = id("second-capture");
    let mut port = Port::new(&second.contract, b"refined-output");
    let mut owner = second.owner();
    execute_at(&mut owner, &mut port, &TIMES).unwrap();
    owner.prepare_post_payment_cohort().unwrap();
    assert_eq!(account.snapshot().issued_counters, 4);
    assert_eq!(
        account.snapshot().spent_units,
        first_spent + owner.local_spent_units() + owner.post_payment_work_units().unwrap()
    );
    assert_eq!(account.snapshot().maximum_units, 200_000_000);
}

#[test]
fn a_clock_and_a_frozen_numeric_profile_are_required_before_effects() {
    assert!(matches!(
        ControlledCaptureClockV1::new(/*quantum_ns*/ 0),
        Err(ControlledCaptureErrorV1::Clock)
    ));
    for wrong_clock in [true, false] {
        let mut f = Fixture::new(
            ControlledImageActionV1::StopEmit,
            /*limit*/ 200_000_000,
        );
        if wrong_clock {
            f.clock = ControlledCaptureClockV1::new(/*quantum_ns*/ 2_000).unwrap();
        } else {
            f.contract.information.numeric_profile_digest = digest("caller-changed-clock-utility");
        }
        let account = f.account.clone();
        let error =
            ControlledActionCaptureOwnerV1::new(&f.account, &f.clock, &mut f.journal, &f.contract)
                .unwrap_err();
        assert_eq!(error, ControlledCaptureErrorV1::Binding);
        assert_eq!(account.snapshot().spent_units, 1 + SETUP_WORK);
        assert!(account.snapshot().first_failure.is_some());
        assert_eq!(f.journal.entries().count(), 1);
    }
}

#[test]
fn equal_final_cost_and_service_clock_do_not_erase_public_prepay_history() {
    let mut bindings = Vec::new();
    let mut audit_evidence = Vec::new();
    for pay_end in [300, 800, 1_300] {
        let mut f = Fixture::new(
            ControlledImageActionV1::StopEmit,
            /*limit*/ 200_000_000,
        );
        let mut port = Port::new(&f.contract, b"draft-output");
        let mut owner = f.owner();
        execute_at(&mut owner, &mut port, &[0, 100, pay_end, 2_000, 3_000]).unwrap();
        let source = owner.prepare_post_payment_cohort().unwrap();
        assert_eq!(source.context().start_clock(), 2);
        assert_eq!(
            source.context().accumulated_cost(),
            FixedQ32::from_raw(3 * Q / 8)
        );
        bindings.push(source.context().public_bindings().information());
        audit_evidence.push(source.records()[0].evidence());
    }
    assert_eq!(bindings[0], bindings[1]); // Sub-tick nanoseconds are audit-only in this profile.
    assert_ne!(audit_evidence[0], audit_evidence[1]);
    assert_ne!(bindings[0], bindings[2]);
}
