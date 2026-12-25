//! Explicit research host fixtures around the real public canonical preparation.
//! They authorize no production RunStart, V3 product admission or external effect.
use super::clock::Clock;
use super::contract::Invocation;
use super::contract::MAX_ACTIVE_NS;
use super::contract::Q;
use super::contract::SharedProfile;
use super::contract::Window;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_agentd::*;
use codex_hepta_context_compiler::*;
use codex_hepta_intelligence::*;
use codex_hepta_intelligence_eval::*;
use codex_hepta_intuition::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_ndu::*;
use codex_hepta_neuron::*;
use codex_hepta_objective::*;
use codex_hepta_prompt_optimizer::*;
use codex_hepta_types::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::sync::Arc;
use std::sync::Mutex;

#[allow(dead_code)]
#[path = "../../src/intelligence_product_test_fixture.rs"]
mod product_fixture;
pub(super) use product_fixture::Fixture;
pub(super) use product_fixture::digest;
pub(super) use product_fixture::generation;
pub(super) use product_fixture::id;
pub(super) use product_fixture::probability;
use product_fixture::*;
#[allow(dead_code)]
#[path = "../../src/intelligence_evaluation_test_fixture.rs"]
mod evaluation_fixture;

fn wall_clock_ms() -> std::result::Result<u64, std::time::SystemTimeError> {
    Ok(std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)?
        .as_millis() as u64)
}
pub struct Prepared {
    pub value: Fixture,
    pub record: RunStartRecordV1,
    pub trust: ActivatedLearningTrustV1,
    pub evaluation: Box<dyn AgentdSelectedEvaluationPortV1>,
    pub observed: Arc<Mutex<Vec<AgentdEvaluationBindingV1>>>,
}
pub fn build(
    input: &Invocation,
    profile: &SharedProfile,
    row: &Window,
    index: usize,
    clock: &Clock,
) -> Result<Prepared> {
    let now = clock.sample()?;
    // Reuse the original complete owner fixture, then replace every operative
    // objective/time/source/generation binding before any product preparation.
    let mut value = fixture();
    let mut objective_profile = value.inputs.objective_profile.clone();
    objective_profile.maximum_source_age_micros = MAX_ACTIVE_NS / 1000;
    let mut envelope = value.inputs.objective_envelope.clone();
    envelope.request_id = input.invocation_id.clone();
    envelope.observed_at = input.clock.observed_rfc3339.clone();
    envelope.deadline = Some(input.clock.deadline_rfc3339.clone());
    envelope.structured_intent.provenance.source_digest = Digest32::of_parts(&[
        b"hepta.research.har.objective-source.v1\0",
        input.profile.digest()?.as_array(),
    ]);
    envelope.structured_intent.resources.time_micros = input.clock.remaining_unit_active_ns / 1000;
    envelope.structured_intent.resources.compute_micros =
        input.clock.remaining_unit_active_ns / 1000;
    envelope.structured_intent.resources.memory_bytes = super::contract::MAX_RSS;
    envelope.intent_digest = canonical_objective_intent_digest_v1(&envelope)?;
    let mut objective_context = objective_context(&objective_profile, &envelope);
    objective_context.now_unix_micros = now
        .unix_ms
        .checked_mul(1000)
        .ok_or_else(|| anyhow::anyhow!("clock"))?;
    let admitted =
        admit_and_compile_objective_v1(&envelope, &objective_profile, &objective_context)?;
    let objective = admitted
        .compile_result
        .map_err(|error| anyhow::anyhow!("objective did not compile: {error:?}"))?
        .objective
        .semantic_digest;
    value.inputs.objective_profile = objective_profile;
    value.inputs.objective_envelope = envelope;
    value.inputs.objective_context = objective_context;

    value.request.run_id = StableId::new(input.run_id.clone())?;
    value.request.legal_candidates.state_digest = objective;
    value.request.legal_candidates.candidates.insert(
        0,
        LegalActionCandidateV1 {
            candidate_id: id("abstain"),
            support_digest: digest("abstain-support"),
        },
    );
    value.inputs.utility_contributions.objective_digest = objective;
    value.inputs.utility_contributions.generation = generation(1);
    for contribution in &mut value.inputs.utility_contributions.contributions {
        contribution.objective_digest = objective;
        contribution.generation = generation(1);
        contribution.support_digest = row.binding()?;
    }
    let ndu = evaluate_candidates_with_policy(
        value.inputs.utility_contributions.clone(),
        value.inputs.utility_profile.clone(),
        value.inputs.utility_scalarization.clone(),
        value.inputs.utility_policy.clone(),
    )?;
    let native = &mut value.inputs.neural_config;
    native.generation = generation(1);
    native.normalization_digest = profile.encodings.normalizer.digest()?;
    native.temporal_decay_q24 = 0;
    native.inhibition_gain_q24 = 0;
    native.inhibition.clear();
    native.activity_decay_q24 = 0;
    native.target_activity_q24 = 0;
    native.threshold_rate_q24 = 0;
    native.threshold_min_q24 = 0;
    native.threshold_max_q24 = 0;
    native.eligibility_decay_q24 = 0;
    let tick = &mut value.inputs.neural_tick;
    tick.scope_digest = CellScopeV1 {
        agent_id: id("research.har.agent"),
        cell_id: StableId::new(profile.logical_cell_id.clone())?,
        run_id: value.request.run_id.clone(),
        principal_digest: value.inputs.objective_profile.principal_scope_digest,
    }
    .digest();
    tick.objective_digest = objective;
    tick.ndu_digest = ndu.evaluation_digest_v2;
    tick.body_digest = row.binding()?;
    tick.input_digest = row.binding()?;
    tick.sequence = index as u64 + 1;
    tick.monotonic_micros = now.monotonic_ns / 1000;
    tick.prediction_q24 = vec![0; 5];
    value.inputs.prompt_request.objective_digest = objective;
    value.inputs.evaluation_request.objective_digest = objective;

    let intuition = &mut value.inputs.intuition_request;
    intuition.decision_id = value.request.run_id.clone();
    intuition.objective_digest = objective;
    intuition.policy_generation = 1;
    intuition.sequence = index as u64 + 1;
    intuition.calibration.generation = 1;
    intuition.calibration.expires_after_sequence = 64;
    intuition.ood.generation = 1;
    intuition.ood.expires_after_sequence = 64;
    ensure!(
        intuition.minimum_confidence.raw() == (Q as u64) << 7,
        "original fixed half threshold"
    );
    let mut abstain = intuition.candidates[0].clone();
    abstain.candidate_id = id("abstain");
    abstain.utility = FixedQ32::ZERO;
    abstain.support_digest = digest("abstain-support");
    intuition.candidates.insert(0, abstain);
    intuition.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&intuition.candidates)?;
    intuition.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&intuition.candidates)?;
    intuition.completeness.candidate_count = 2;

    for owner in &mut value.owners {
        if owner.owner_id.as_str() == "learning.eval" {
            owner.key_digest =
                Digest32::of_bytes(&SigningKey::from_bytes(&[47; 32]).verifying_key().to_bytes());
        }
    }
    value.request.snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest: objective,
        authority_epoch: 11,
        body_generation: generation(1),
        configuration_digest: input.profile.digest()?,
        revocation_frontier_digest: digest("research-fixture-revocation-frontier"),
        owner_bindings: value.owners.clone(),
    })?;
    value.inputs.context_request.run_snapshot_digest = value.request.snapshot.digest();
    value.inputs.context_request.objective_digest = objective;
    value.inputs.context_request.items[0].content_digest = row.binding()?;
    value.inputs.context_request.items[0].source_digest =
        super::features::source_frontier(input, profile)?;
    let context = compile(value.inputs.context_request.clone())?;
    let legal = build_legal_candidates(value.request.legal_candidates.clone())?;
    let binding = |candidate: &str| AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: objective,
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: context.context_digest,
        candidate_set_digest: legal.candidate_set_digest,
        selected_candidate_id: id(candidate),
    };
    // Both independent candidate materials exist before the unknown Reader
    // output. The evaluator below only binds the actually selected use.
    let (trust, read) = evaluation_fixture::evidence_fixture(&binding("action.read"), now.unix_ms);
    let (other, abstain) = evaluation_fixture::evidence_fixture(&binding("abstain"), now.unix_ms);
    ensure!(
        trust.verifier().trust_digest() == other.verifier().trust_digest(),
        "same independent fixture trust"
    );
    value.inputs.signed_evaluation = None;
    let observed = Arc::new(Mutex::new(Vec::new()));
    let evaluation = Box::new(Selected {
        materials: [read, abstain],
        observed: Arc::clone(&observed),
        clock: clock.clone(),
    });
    let mut record = product_fixture::run_record(&value, "research.har.agent");
    record.authentication.expires_at_ms = clock.expiry_ms();
    record.admission.observed_at_unix_micros = now
        .unix_ms
        .checked_mul(1000)
        .ok_or_else(|| anyhow::anyhow!("clock"))?;
    record.admission.deadline_unix_micros = clock
        .expiry_ms()
        .checked_mul(1000)
        .ok_or_else(|| anyhow::anyhow!("clock"))?;
    record.admission.supplied_source_digest = row.binding()?;
    record.admission.admitted_source_digest = row.binding()?;
    record.runtime_body_digest = value.inputs.neural_tick.body_digest;
    Ok(Prepared {
        value,
        record,
        trust,
        evaluation,
        observed,
    })
}
pub fn neural_input(value: &Fixture, remaining_micros: u64) -> Result<CanonicalPortInputV1> {
    Ok(CanonicalPortInputV1 {
        run_id: value.request.run_id.clone(),
        snapshot_digest: value.request.snapshot.digest(),
        objective_digest: value.request.snapshot.objective_digest(),
        candidate_set_digest: build_legal_candidates(value.request.legal_candidates.clone())?
            .candidate_set_digest,
        predecessor_digest: value.inputs.neural_tick.ndu_digest,
        budget_micros: remaining_micros,
        stage: CanonicalStageV1::NeuralSignalCollected,
    })
}
pub fn runner(
    path: &std::path::Path,
    value: &Fixture,
    trust: ActivatedLearningTrustV1,
) -> Result<AgentdIntelligenceProductRunnerV1> {
    ensure!(!path.exists(), "new authority fixture file");
    write_authority_file(
        path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    Ok(
        AgentdIntelligenceProductRunnerV1::new(path.to_path_buf(), authority_verifier())?
            .with_evaluation_trust(trust)?,
    )
}
pub fn rejected(label: &str) -> CanonicalPortFailureV1 {
    CanonicalPortFailureV1 {
        class: CanonicalPortFailureClassV1::Rejected,
        evidence_digest: Digest32::of_bytes(label.as_bytes()),
    }
}
struct Selected {
    materials: [AgentdSignedEvaluationV1; 2],
    observed: Arc<Mutex<Vec<AgentdEvaluationBindingV1>>>,
    clock: Clock,
}
impl AgentdSelectedEvaluationPortV1 for Selected {
    fn material_for_use(
        &mut self,
        binding: &AgentdEvaluationBindingV1,
        remaining: u64,
    ) -> std::result::Result<AgentdSignedEvaluationV1, CanonicalPortFailureV1> {
        if remaining == 0 || self.clock.sample().is_err() {
            return Err(rejected("original scientific deadline"));
        }
        let mut value = self
            .materials
            .iter()
            .find(|v| v.bundle.candidate_id == binding.selected_candidate_id)
            .cloned()
            .ok_or_else(|| rejected("candidate was not independently prequalified"))?;
        let payload = intelligence_evaluation_binding_payload_v1(binding, &value.evidence)
            .map_err(|_| rejected("actual selected evaluation binding"))?;
        value.use_attestation.payload_digest = Digest32::of_bytes(&payload);
        value.use_attestation.signature = SigningKey::from_bytes(&[47; 32])
            .sign(&value.use_attestation.signing_bytes())
            .to_bytes();
        self.observed
            .lock()
            .map_err(|_| rejected("evaluation capture poisoned"))?
            .push(binding.clone());
        Ok(value)
    }
}
