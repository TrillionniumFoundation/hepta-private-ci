//! Authored rows and signed durable owner records; no physical-worker claim.

use super::ledger;
use super::memory::MemoryFixture;
use super::numerical::TestResult;
use codex_hepta_agentd::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_neuron::CellHeadSourceRowsViewV1;
use ledger::digest;
use ledger::id;
use ledger::sign;

pub struct ReservedFixture {
    pub files: ledger::Fixture,
    pub writer: LedgerWriter,
    pub dataset: ReservedDatasetSnapshotReceiptV1,
    pub outcome: ProductionReservedOutcomeV3,
    pub clock: super::numerical::Clock,
}

impl ReservedFixture {
    pub fn new() -> TestResult<Self> {
        let files = ledger::Fixture::new();
        let mut writer = files.writer();
        let decision = ledger::decision();
        let input = ProductionInputReservationV1 {
            record_id: id("reserved-input"),
            episode_id: decision.episode_id.clone(),
            context: InputReservationContextV1 {
                ledger_binding: digest("production-ledger-binding"),
                predecessor_chain_digest: writer.snapshot()?.head_digest,
                run_start_owner: id("run-owner"),
                run_start_sequence: 1,
                run_start_record_digest: digest("run-record"),
                run_start_chain_digest: digest("run-chain"),
                run_start_authentication_digest: digest("run-auth"),
                capture_scope_digest: digest("capture-scope"),
                capture_sequence: 1,
                capture_record_digest: digest("capture-record"),
                capture_chain_digest: digest("capture-chain"),
                request_bytes: 32,
                request_digest: digest("request"),
                run_context_bytes: 64,
                run_context_digest: digest("context"),
                run_snapshot_digest: decision.run_snapshot_digest,
                objective_digest: decision.objective_digest,
                policy_digest: decision.policy_digest,
                input_profile_digest: digest("hepta.agentd.durable-invocation-input.v1"),
                budget_digest: digest("budget"),
                lifecycle_fence_digest: digest("fence"),
                authority_epoch: 19,
                lifecycle_generation: 3,
            },
            expected_trust_distribution_digest: writer.trust_distribution_digest(),
            expected_trust_generation: writer.trust_generation(),
        };
        let evidence = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &input_reservation_signing_payload_v1(&input)?,
        );
        let InputReservationAppendOutcomeV1::Fresh(admitted) =
            writer.append_input_reservation_v1(input.clone(), &evidence, /*now*/ 50)?
        else {
            return Err("expected original reservation".into());
        };
        let request = ProductionReservedDecisionV3 {
            decision,
            reservation: DecisionReservationBindingV1 {
                reservation_record_id: input.record_id,
                reservation_sequence: admitted.append().sequence.get(),
                reservation_event_digest: admitted.append().event_digest,
                reservation_chain_digest: admitted.append().chain_digest,
                input_context_digest: input_reservation_context_digest_v1(&input.context)?,
                canonical_envelope_digest: digest("claimed-envelope"),
                canonical_trace_digest: digest("claimed-trace"),
                prepared_policy_digest: digest("claimed-policy"),
            },
            expected_predecessor: admitted.append().chain_digest,
            expected_trust_distribution_digest: writer.trust_distribution_digest(),
            expected_trust_generation: writer.trust_generation(),
        };
        let evidence = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &reserved_decision_signing_payload_v3(&request)?,
        );
        let appended = writer.append_reserved_decision_v3(request, &evidence, /*now*/ 50)?;
        let outcome = ProductionReservedOutcomeV3 {
            outcome: ledger::outcome("reserved-result", "reserved-result-id", None, 120),
            decision: ReservedOutcomeBindingV1 {
                decision_record_id: id("decision-record"),
                decision_sequence: appended.sequence.get(),
                decision_event_digest: appended.event_digest,
                decision_chain_digest: appended.chain_digest,
            },
        };
        let evidence = sign(
            writer.verifier(),
            "observer",
            LearningEvidenceRoleV1::Observer,
            &reserved_outcome_signing_payload_v3(&outcome)?,
        );
        writer.append_reserved_outcome_v3(
            appended.chain_digest,
            outcome.clone(),
            &evidence,
            /*now*/ 50,
        )?;
        let plan = DatasetFreezePlanV2 {
            snapshot_id: id("reserved-training-dataset"),
            objective_digest: digest("objective"),
            inclusion_policy_digest: digest("all-reserved-qualified"),
        };
        let evidence = sign(
            writer.verifier(),
            "evaluator",
            LearningEvidenceRoleV1::Evaluator,
            &reserved_dataset_freeze_signing_payload_v1(&writer.snapshot()?, &plan)?,
        );
        let dataset = writer.freeze_reserved_dataset_v1(plan, &evidence, /*now*/ 50)?;
        let clock = super::numerical::Clock {
            now: std::sync::atomic::AtomicU64::new(50),
            reads: std::sync::atomic::AtomicUsize::new(0),
            expire_at_read: std::sync::atomic::AtomicUsize::new(usize::MAX),
        };
        Ok(Self {
            files,
            writer,
            dataset,
            outcome,
            clock,
        })
    }

    pub fn relations(
        &self,
        memory: &MemoryFixture,
        rows: &CellHeadSourceRowsViewV1,
    ) -> TestResult<Vec<Vec<SignedReservedDecisionReplayBindingV1>>> {
        memory
            .uses
            .iter()
            .map(|sources| {
                let mut result = Vec::new();
                for source in sources {
                    for binding in reserved_decision_replay_bindings_v1(
                        &self.writer,
                        &self.dataset,
                        source,
                        rows,
                        /*now*/ 50,
                    )? {
                        let evidence = sign(
                            self.writer.verifier(),
                            "generator",
                            LearningEvidenceRoleV1::Generator,
                            &reserved_decision_replay_payload_v1(&binding)?,
                        );
                        result.push(SignedReservedDecisionReplayBindingV1 { binding, evidence });
                    }
                }
                Ok(result)
            })
            .collect()
    }

    pub fn groups<'a>(
        &'a self,
        memory: &'a MemoryFixture,
        relations: &'a [Vec<SignedReservedDecisionReplayBindingV1>],
    ) -> Vec<CellHeadReservedMemoryGroupV1<'a>> {
        memory
            .groups
            .iter()
            .zip(relations)
            .map(|(payload, relations)| CellHeadReservedMemoryGroupV1 {
                payload: payload.clone(),
                ledger: &self.writer,
                dataset: &self.dataset,
                relations,
            })
            .collect()
    }

    pub fn correct(&mut self) -> TestResult {
        self.outcome.outcome = ledger::outcome(
            "corrected-result",
            "corrected-id",
            Some("reserved-result-id"),
            180,
        );
        let evidence = sign(
            self.writer.verifier(),
            "observer",
            LearningEvidenceRoleV1::Observer,
            &reserved_outcome_signing_payload_v3(&self.outcome)?,
        );
        let predecessor = self.writer.snapshot()?.head_digest;
        self.writer.append_reserved_outcome_v3(
            predecessor,
            self.outcome.clone(),
            &evidence,
            /*now*/ 50,
        )?;
        Ok(())
    }
}
