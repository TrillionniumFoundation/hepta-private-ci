//! Isolated single-use canonical inputs. All credentials are published test fixtures.
use codex_hepta_agentd::*;
use codex_hepta_intelligence::{CanonicalPortFailureV1, CanonicalIntelligenceSnapshotV1};
use codex_hepta_intuition::*;
use codex_hepta_learning_ledger::{
    LearningEvidenceRoleV1 as Role,SignedLearningEvidenceV1,RunStartRecordV1,decision_signing_payload_v2};
use codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1;
use codex_hepta_types::{Digest32,StableId,ProbabilityQ32};
use codex_hepta_context_compiler::{ContextItem,ContextRole};
use std::sync::{Arc,Mutex};
use crate::owners::{digest,Signing};
use crate::registered::Registration;

#[derive(Default)]
pub struct Seen {
    pub opens: usize,
    pub evaluation: Option<AgentdEvaluationBindingV1>,
    pub decision: Option<NativeTerminalDecisionV1>,
}
type Observations = Arc<Mutex<Seen>>;

pub struct Provider {
    pub signing: Arc<Signing>,
    pub reg: Registration,
    pub seen: Observations,
    pub head: Digest32,
}

struct Selected {
    signing: Arc<Signing>,
    seen: Observations,
}

impl AgentdSelectedEvaluationPortV1 for Selected {
    fn material_for_use(&mut self, binding:&AgentdEvaluationBindingV1, remaining_micros:u64)
        -> Result<AgentdSignedEvaluationV1,CanonicalPortFailureV1> {
        assert!(remaining_micros>0);
        assert_eq!(binding.run_id.as_str(),crate::record::RUN);
        assert_eq!(binding.selected_candidate_id.as_str(),"action.read");
        assert_eq!(binding.objective_digest,self.signing.verifier.objective_digest());
        assert!(self.seen.lock().unwrap().evaluation.replace(binding.clone()).is_none());
        Ok(crate::evaluation::material(binding,&self.signing))
    }
}

impl AgentdDecisionEvidenceOwnerV1 for Selected {
    fn evidence(self:Box<Self>,prepared:&PreparedAgentdIntuitionDecisionV3,predecessor:Digest32)
        -> Result<SignedLearningEvidenceV1,AgentdError> {
        let decision=prepared.production_decision().expect("selected").clone();
        let mut seen=self.seen.lock().unwrap();
        let observed=seen.evaluation.as_ref().expect("evaluation before decision");
        assert_eq!(decision.episode_id,observed.run_id);
        assert_eq!(decision.run_snapshot_digest,observed.snapshot_digest);
        assert_eq!(decision.selected_candidate_id,observed.selected_candidate_id);
        let evidence=self.signing.sign(Role::Generator,&decision_signing_payload_v2(&decision)
            .expect("payload")).expect("decision signature");
        assert!(seen.decision.replace(NativeTerminalDecisionV1 {
            predecessor,decision,evidence:evidence.clone(),
        }).is_none());
        Ok(evidence)
    }
}

pub fn profile()->CanonicalPolicyProfileV1 {
    CanonicalPolicyProfileV1 {
        profile_id:StableId::new("test.policy").unwrap(),
        policy_digest:digest("intuition-policy"),objective_class_digest:digest("objective-class"),
        generation:7,valid_from_sequence:1,expires_after_sequence:10,
        minimum_confidence:ProbabilityQ32::from_raw(ProbabilityQ32::ONE.raw()/2).unwrap(),
        maximum_ece_ppm:50_000,maximum_ood_false_acceptance_ppm:5_000,
        maximum_in_domain_score:ProbabilityQ32::from_raw(ProbabilityQ32::ONE.raw()/4).unwrap(),
        risk_rule:CanonicalRiskRuleV1::HighOnlySlowPath,
        scorer:LearnedScorerContractV1 {
            model_digest:digest("fixture.scorer"),
            feature_schema_digest:digest("feature-schema"),
            output_schema_digest:digest("output-schema"),
            score_semantics_digest:digest("score-semantics"),
            scorer_contract_digest:digest("scorer-contract"),
        },
        calibration_dataset_digest:digest("fixture.calibration-data"),
        ood_dataset_digest:digest("fixture.ood-data"),
        calibration_artifact_digest:digest("calibration-artifact"),
        ood_artifact_digest:digest("ood-artifact"),
    }
}

pub fn pins()->AgentdIntuitionPolicyPinsV2 {
    let profile=profile();
    AgentdIntuitionPolicyPinsV2 {
        policy_profile_digest:canonical_policy_profile_digest_v1(&profile).unwrap(),
        policy_digest:profile.policy_digest,
        policy_generation:PolicyGeneration::new(profile.generation).unwrap(),
        objective_class_digest:profile.objective_class_digest,
        model_artifact_digest:profile.scorer.model_digest,
        scorer_contract_digest:profile.scorer.scorer_contract_digest,
        calibration_artifact_digest:profile.calibration_artifact_digest,
        ood_artifact_digest:profile.ood_artifact_digest,
        risk_rule_digest:intuition_risk_rule_digest_v1(profile.risk_rule),rng_owner_digest:None,
    }
}

impl AgentdOrdinaryOwnerV1 for Provider {
    fn open(&self, identity:&AgentdIdentity,record:&RunStartRecordV1,
            material:&AgentdCanonicalObjectiveMaterialV1<'_>)
        -> Result<AgentdOrdinaryInputsV1,AgentdError> {
        assert_eq!(identity.spawn_generation+1,record.snapshot.generation);
        assert_eq!(record.snapshot.objective_digest,self.signing.verifier.objective_digest());
        assert_eq!(record.snapshot.prompt_registry_digest,self.reg.registry);
        assert_eq!(record.snapshot.model_tuple_digest,self.reg.tuple.digest());
        assert_eq!(record.snapshot.run_id.as_str(),crate::record::RUN);
        let mut seen=self.seen.lock().unwrap();
        assert_eq!(seen.opens,0);
        seen.opens+=1;
        drop(seen);
        let binding=&self.reg.binding;
        let classified_items=vec![ContextItem {
            item_id:binding.realization_id.clone(),role:ContextRole::TrustedInstruction,
            content_digest:binding.payload_digest,source_digest:binding.digest(),
            token_count:u64::from(binding.token_cost),contains_secret:false,
        }];
        let (request,inputs)=crate::product::prepare(material,record,&self.reg);
        let policy=&inputs.intuition_request;
        let enumeration=PromptEnumerationRequestV1 {
            set_id:StableId::new("test.set").unwrap(),objective_digest:record.snapshot.objective_digest,
            state_digest:policy.state_digest,generation_vector_digest:request.snapshot.digest(),
            model_tuple:self.reg.tuple.clone(),now_unix_ms:crate::owners::now_ms().unwrap(),
            required_factor_ids:vec![binding.factor_id.clone()],maximum_candidates:8,
            selection_grammar_digest:policy.completeness.grammar_digest,
        };
        let profile=profile();
        let scoring=ScoringCommitmentV2 {
            model_artifact_digest:profile.scorer.model_digest,
            feature_snapshot_digest:policy.state_digest,
            feature_schema_digest:profile.scorer.feature_schema_digest,
            scorer_contract_digest:profile.scorer.scorer_contract_digest,
            candidate_identity_digest:canonical_candidate_identity_digest_v2(&policy.candidates).unwrap(),
            scored_outputs_digest:canonical_scored_outputs_digest_v2(policy).unwrap(),
            policy_digest:policy.policy_digest,
            policy_generation:PolicyGeneration::new(policy.policy_generation).unwrap(),
        };
        let assignment=AssignmentCommitmentV2::Deterministic {
            distribution_digest:canonical_assignment_distribution_digest_v2(policy).unwrap(),
        };
        let s=&self.signing;
        let completeness_evidence=s.sign(Role::Generator,
            &canonical_completeness_evidence_payload_v1(policy).unwrap()).unwrap();
        let profile_qualification_evidence=s.sign(Role::Evaluator,
            &canonical_profile_qualification_payload_v1(&profile).unwrap()).unwrap();
        let runtime_evidence=s.sign(Role::Observer,
            &canonical_runtime_commitment_payload_v2(policy,&profile,&scoring,&assignment).unwrap()).unwrap();
        let intuition_product=Some(AgentdIntuitionProductInvocationV1 {
            profile,scoring,assignment,completeness_evidence,profile_qualification_evidence,
            runtime_evidence,expected_ledger_head:self.head,decision_evidence:None,
        });
        let selected=||Selected { signing:Arc::clone(s),seen:Arc::clone(&self.seen) };
        Ok(AgentdOrdinaryInputsV1 {
            invocation:AgentdIntelligenceInvocationV1{ request,inputs,intuition_product },
            enumeration,classified_items,evaluation:Box::new(selected()),decision:Box::new(selected()),
        })
    }
}
