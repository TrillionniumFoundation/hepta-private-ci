//! Qualification-only receipt producers for durable recovery tests. The
//! original canonical compiler and SQLite writers still execute; these ports
//! do not assert production authority, hosted-model identity or actual HTTP.

use super::*;
use codex_hepta_contracts::PROVIDER_EVIDENCE_SCHEMA_VERSION;
use codex_hepta_contracts::ProviderInvocationIntent;
use codex_hepta_contracts::ProviderRequestBinding;
use codex_hepta_contracts::ProviderRequestKind;
use codex_hepta_contracts::ProviderTransport;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence::CanonicalBudgetV1;
use codex_hepta_intelligence::CanonicalFreshnessOracleV1;
use codex_hepta_intelligence::CanonicalIntelligenceError;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::CanonicalOwnerPortsV1;
use codex_hepta_intelligence::CanonicalPortDecisionV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalPortReceiptV1;
use codex_hepta_intelligence::CanonicalRunOutcomeV1;
use codex_hepta_intelligence::CanonicalSnapshotRequestV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intelligence::CurrentOwnerStateV1;
use codex_hepta_intelligence::IntelligenceHostEnvelopeV1;
use codex_hepta_intelligence::LegalActionCandidateSetRequestV1;
use codex_hepta_intelligence::LegalActionCandidateV1;
use codex_hepta_intelligence::OwnerBindingV1;
use codex_hepta_intelligence::prepare_intelligence_run;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;

pub(super) fn original_canonical_material(
    record: &RunStartRecordV1,
) -> (CanonicalIntelligenceSnapshotV1, IntelligenceHostEnvelopeV1) {
    let snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest: record.snapshot.objective_digest,
        authority_epoch: record.snapshot.authority_epoch,
        body_generation: Generation::new(record.snapshot.generation).expect("fixture generation"),
        configuration_digest: digest("qualified canonical configuration"),
        revocation_frontier_digest: digest("qualified canonical revocations"),
        owner_bindings: [
            "objective.compiler",
            "utility.ndu",
            "neuron.runtime",
            "prompt.optimizer",
            "intuition.policy",
            "context.compiler",
            "learning.eval",
        ]
        .iter()
        .map(|name| OwnerBindingV1 {
            owner_id: id(name),
            generation: Generation::new(1).expect("fixture owner generation"),
            implementation_digest: digest(&format!("{name}.implementation")),
            key_digest: digest(&format!("{name}.key")),
            key_epoch: 1,
        })
        .collect(),
    })
    .expect("original canonical snapshot compiler");
    let request = CanonicalIntelligenceRunRequestV1 {
        run_id: record.snapshot.run_id.clone(),
        snapshot: snapshot.clone(),
        legal_candidates: LegalActionCandidateSetRequestV1 {
            candidate_set_id: id("recovery.qualification.candidates"),
            state_digest: record.snapshot.objective_digest,
            generator_id: id("intelligence.control"),
            grammar_digest: digest("qualified candidate grammar"),
            candidates: vec![LegalActionCandidateV1 {
                candidate_id: id("recovery.qualification.candidate"),
                support_digest: digest("qualified candidate support"),
            }],
            support_floor_ppm: 1,
        },
        budget: CanonicalBudgetV1 {
            total_micros: 7_000_000,
            objective_micros: 1_000_000,
            utility_micros: 1_000_000,
            neural_micros: 1_000_000,
            prompt_micros: 1_000_000,
            intuition_micros: 1_000_000,
            context_micros: 1_000_000,
            evaluation_micros: 1_000_000,
        },
    };
    let CanonicalRunOutcomeV1::Ready(envelope) = prepare_intelligence_run(
        request,
        &mut QualificationPorts,
        &mut QualificationOracle(snapshot.clone()),
    )
    .expect("actual canonical compiler") else {
        panic!("qualification selected ready path");
    };
    (snapshot, envelope)
}

struct QualificationOracle(CanonicalIntelligenceSnapshotV1);
impl CanonicalFreshnessOracleV1 for QualificationOracle {
    fn current(
        &mut self,
        owner_id: &StableId,
    ) -> Result<CurrentOwnerStateV1, CanonicalIntelligenceError> {
        let owner = self.0.binding(owner_id.as_str())?;
        Ok(CurrentOwnerStateV1 {
            owner_id: owner.owner_id.clone(),
            generation: owner.generation,
            implementation_digest: owner.implementation_digest,
            key_digest: owner.key_digest,
            key_epoch: owner.key_epoch,
            authority_epoch: self.0.authority_epoch(),
            revocation_frontier_digest: self.0.revocation_frontier_digest(),
        })
    }
}

struct QualificationPorts;
impl QualificationPorts {
    fn receipt(
        input: &CanonicalPortInputV1,
        owner: &str,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        Ok(CanonicalPortReceiptV1 {
            stage: input.stage,
            producer: id(owner),
            snapshot_digest: input.snapshot_digest,
            predecessor_digest: input.predecessor_digest,
            output_digest: if input.stage == CanonicalStageV1::ObjectiveValidated {
                input.objective_digest
            } else {
                digest(&format!("qualified historical {owner} output"))
            },
            decision: if input.stage == CanonicalStageV1::IntuitionDecided {
                CanonicalPortDecisionV1::Selected {
                    candidate_id: id("recovery.qualification.candidate"),
                    propensity: ProbabilityQ32::ONE,
                }
            } else {
                CanonicalPortDecisionV1::Continue
            },
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
macro_rules! qualification_port {
    ($method:ident, $owner:literal) => {
        fn $method(
            &mut self,
            input: &CanonicalPortInputV1,
        ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
            Self::receipt(input, $owner)
        }
    };
}
impl CanonicalOwnerPortsV1 for QualificationPorts {
    qualification_port!(validate_objective, "objective.compiler");
    qualification_port!(evaluate_utility, "utility.ndu");
    qualification_port!(collect_neural_signal, "neuron.runtime");
    qualification_port!(build_prompt_portfolio, "prompt.optimizer");
    qualification_port!(decide_intuition, "intuition.policy");
    qualification_port!(compile_context, "context.compiler");
    qualification_port!(evaluate_candidate, "learning.eval");
}

pub(super) fn provider_intent() -> ProviderInvocationIntent {
    ProviderInvocationIntent::for_host_attempt_id(
        "attempt:one",
        ProviderRequestBinding {
            schema_version: PROVIDER_EVIDENCE_SCHEMA_VERSION,
            thread_id: "thread:one".to_owned(),
            turn_id: "turn:one".to_owned(),
            host_request_binding_id_sha256: Sha256Digest::for_bytes(b"request:one"),
            request_kind: ProviderRequestKind::Turn,
            provider_id: "qualification-provider".to_owned(),
            provider_config_sha256: Sha256Digest::for_bytes(b"qualified provider configuration"),
            model: "gpt-test".to_owned(),
            transport: ProviderTransport::Http,
            endpoint_sha256: Sha256Digest::for_bytes(b"qualified endpoint"),
            logical_request_sha256: Sha256Digest::for_bytes(b"qualified logical request"),
            wire_semantic_sha256: Sha256Digest::for_bytes(b"qualified wire semantics"),
            ephemeral_input_sha256: Some(Sha256Digest::for_bytes(b"qualified ephemeral digest")),
            ephemeral_input_witness_sha256: Some(Sha256Digest::for_bytes(
                b"qualified ephemeral witness",
            )),
            previous_response_id_sha256: None,
            generate: true,
        },
    )
}
