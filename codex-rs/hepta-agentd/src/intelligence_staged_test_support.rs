//! Protocol fixtures only: real owner kernels and signature verification, not
//! independent model measurements or evidence of agent capability improvement.

use super::*;
use crate::intelligence_product::evaluation_tests::evidence_fixture;
use crate::intelligence_staged::AgentdOwnerInputPlanV1;
use codex_hepta_context_compiler::ContextCompilationReceipt;
use codex_hepta_intuition::CalibratedIntuitionReceiptV1;
use codex_hepta_ndu::NduEvaluationReceiptV2;
use std::sync::Arc;
use std::sync::Mutex;

#[derive(Clone, Copy, Debug)]
pub(super) enum Mode {
    Valid,
    WrongNeuralPredecessor,
    NeuralUnavailable,
    EvaluationUnavailable,
    WrongContext,
    WrongCandidate,
    WrongRun,
    CorruptSignature,
}

#[derive(Default)]
pub(super) struct Observations {
    pub utility: Option<NduEvaluationReceiptV2>,
    pub selection: Option<CalibratedIntuitionReceiptV1>,
    pub context: Option<ContextCompilationReceipt>,
    pub calls: Vec<&'static str>,
}

pub(super) struct TestBuilder {
    pub config: SparseConfig,
    pub tick: SparseTick,
    pub previous: Option<SparseCheckpoint>,
    pub mode: Mode,
    pub observed: Arc<Mutex<Observations>>,
    pub evidence_now: u64,
    pub evaluation_gate: Option<std::sync::mpsc::Receiver<()>>,
}

impl crate::AgentdIntelligenceStageInputBuilderV1 for TestBuilder {
    fn build_neural(
        &mut self,
        input: &CanonicalPortInputV1,
        utility: &NduEvaluationReceiptV2,
    ) -> Result<crate::AgentdNeuralStageInputsV1, CanonicalPortFailureV1> {
        let mut observed = self.observed.lock().unwrap();
        observed.calls.push("neural");
        observed.utility = Some(utility.clone());
        drop(observed);
        if matches!(self.mode, Mode::NeuralUnavailable) {
            return Err(CanonicalPortFailureV1 {
                class: CanonicalPortFailureClassV1::Unavailable,
                evidence_digest: digest("actual owner read unavailable"),
            });
        }
        assert_eq!(utility.base.objective_digest, input.objective_digest);
        let mut tick = self.tick.clone();
        tick.ndu_digest = if matches!(self.mode, Mode::WrongNeuralPredecessor) {
            digest("foreign NDU")
        } else {
            utility.evaluation_digest_v2
        };
        // Exercise typed data, not just a digest relay: drive depends on the
        // actual owner's evaluated candidate count, unknown to this builder.
        tick.drive_q24[0] = i64::try_from(utility.base.evaluated_candidates.len()).unwrap() * Q24;
        Ok(crate::AgentdNeuralStageInputsV1 {
            config: self.config.clone(),
            tick,
            previous: self.previous.take(),
        })
    }

    fn build_evaluation(
        &mut self,
        input: &CanonicalPortInputV1,
        selection: &CalibratedIntuitionReceiptV1,
        context: &ContextCompilationReceipt,
        _: Option<&crate::SoftwarePredictionObservationV1>,
    ) -> Result<crate::AgentdEvaluationStageInputV1, CanonicalPortFailureV1> {
        let mut observed = self.observed.lock().unwrap();
        observed.calls.push("evaluation");
        observed.selection = Some(selection.clone());
        observed.context = Some(context.clone());
        drop(observed);
        if let Some(gate) = self.evaluation_gate.take() {
            gate.recv().unwrap();
        }
        if matches!(self.mode, Mode::EvaluationUnavailable) {
            return Err(CanonicalPortFailureV1 {
                class: CanonicalPortFailureClassV1::Unavailable,
                evidence_digest: digest("independent evaluator unavailable"),
            });
        }
        let CalibratedDispositionV1::Selected(candidate) = &selection.disposition else {
            panic!("evaluation must not be called on abstention");
        };
        assert_eq!(context.context_digest, input.predecessor_digest);
        let mut binding = AgentdEvaluationBindingV1 {
            run_id: input.run_id.clone(),
            objective_digest: input.objective_digest,
            snapshot_digest: input.snapshot_digest,
            context_receipt_digest: context.context_digest,
            candidate_set_digest: input.candidate_set_digest,
            selected_candidate_id: candidate.clone(),
        };
        match self.mode {
            Mode::WrongContext => binding.context_receipt_digest = digest("foreign context"),
            Mode::WrongCandidate => binding.selected_candidate_id = id("foreign.candidate"),
            Mode::WrongRun => binding.run_id = id("foreign-run"),
            _ => {}
        }
        let (_, mut signed) = evidence_fixture(&binding, self.evidence_now);
        if matches!(self.mode, Mode::CorruptSignature) {
            signed.use_attestation.signature[0] ^= 1;
        }
        Ok(crate::AgentdEvaluationStageInputV1::Independent(signed))
    }
}

pub(super) fn staged_fixture() -> Fixture {
    let mut value = fixture();
    let key = SigningKey::from_bytes(&[47; 32]);
    for owner in &mut value.owners {
        if owner.owner_id.as_str() == "learning.eval" {
            owner.key_digest = Digest32::of_bytes(&key.verifying_key().to_bytes());
        }
    }
    let snapshot = &value.request.snapshot;
    value.request.snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest: snapshot.objective_digest(),
        authority_epoch: snapshot.authority_epoch(),
        body_generation: snapshot.body_generation(),
        configuration_digest: snapshot.configuration_digest(),
        revocation_frontier_digest: snapshot.revocation_frontier_digest(),
        owner_bindings: value.owners.clone(),
    })
    .unwrap();
    value.inputs.context_request.run_snapshot_digest = value.request.snapshot.digest();
    value
}

pub(super) fn staged_inputs(
    inputs: AgentdIntelligenceOwnerInputsV1,
    mode: Mode,
    observed: Arc<Mutex<Observations>>,
    evidence_now: u64,
    evaluation_gate: Option<std::sync::mpsc::Receiver<()>>,
) -> AgentdOwnerInputPlanV1 {
    let mut tick = inputs.neural_tick;
    // No usable future NDU identity is supplied to the staged builder.
    tick.ndu_digest = Digest32::ZERO;
    AgentdOwnerInputPlanV1::Staged {
        inputs: crate::AgentdStagedOwnerInputsV1 {
            objective_envelope: inputs.objective_envelope,
            objective_profile: inputs.objective_profile,
            objective_context: inputs.objective_context,
            utility_contributions: inputs.utility_contributions,
            utility_profile: inputs.utility_profile,
            utility_scalarization: inputs.utility_scalarization,
            utility_policy: inputs.utility_policy,
            prompt_request: inputs.prompt_request,
            intuition_request: inputs.intuition_request,
            context_request: inputs.context_request,
            builder: Box::new(TestBuilder {
                config: inputs.neural_config,
                tick,
                previous: inputs.neural_previous,
                mode,
                observed,
                evidence_now,
                evaluation_gate,
            }),
        },
        prediction: None,
        has_intuition_product: false,
    }
}

pub(super) fn runner(
    value: &Fixture,
    path: PathBuf,
    evidence_now: u64,
) -> AgentdIntelligenceProductRunnerV1 {
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    // Only the fixed test trust is installed here. The discarded evidence is
    // deliberately for an unrelated candidate/context, never used by the run.
    let (trust, _) = evidence_fixture(
        &AgentdEvaluationBindingV1 {
            run_id: id("trust-bootstrap-only"),
            objective_digest: value.request.snapshot.objective_digest(),
            snapshot_digest: digest("unused snapshot"),
            context_receipt_digest: digest("unused context"),
            candidate_set_digest: digest("unused candidates"),
            selected_candidate_id: id("unused.candidate"),
        },
        evidence_now,
    );
    AgentdIntelligenceProductRunnerV1::new(path, authority_verifier())
        .unwrap()
        .with_evaluation_trust(trust)
        .unwrap()
}

pub(super) async fn prepare(
    runner: &AgentdIntelligenceProductRunnerV1,
    request: CanonicalIntelligenceRunRequestV1,
    inputs: AgentdOwnerInputPlanV1,
) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
    let record = crate::objective_runtime::test_run_start_record(
        request.run_id.as_str(),
        1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    runner
        .prepare_plan_for_run_start(&record, request, inputs)
        .await
}
