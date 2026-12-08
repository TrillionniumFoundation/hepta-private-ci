//! Explicit fixed-program development verification. It cannot turn a failed
//! learned selector into an execution-qualified or adopted policy.

use crate::AgentdFinalUseGrantProvider;
use crate::IntuitionPolicyLearningSink;
use crate::NativeTerminalDecisionV1;
use crate::ObservedGoalErrorFeedbackConsumerV1;
use crate::RegisteredSoftwareActionRequestV1;
use crate::RegisteredSoftwareOutcomeOwnerV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;
use crate::FrozenSoftwareFeaturesV1;
use crate::registered_software_action::RegisteredSoftwareFeedbackV1;
use crate::registered_verification_perception::RegisteredProgramPerceptionV1;
use crate::registered_fixed_decision::original_fixed_decision;
use crate::cell_semantic_process::write_new;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::registered_software_process::RegisteredProcessSourceV1;
use crate::registered_software_process::stage_registered_process;
use crate::registered_verification_plan::RegisteredVerificationPlanV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::claim_final_use;
use codex_hepta_contracts::dispatch_final_use_with_witness;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;

/// The original Generator owns its separately enrolled signing key and signs
/// only this explicit fixed verification decision, never model qualification.
pub trait RegisteredVerificationGeneratorV1: Send + Sync {
    fn principal(&self) -> AuthenticatedPrincipalV1;
    fn sign_decision(
        &self,
        decision: &ProductionDecisionV2,
        now: u64,
    ) -> SemanticPredictionResultV1<SignedLearningEvidenceV1>;
}

pub struct RegisteredVerificationControllerV1 {
    plan: Arc<RegisteredVerificationPlanV1>,
    generator: Arc<dyn RegisteredVerificationGeneratorV1>,
    outcomes: Arc<RegisteredSoftwareOutcomeOwnerV1>,
    final_use: FinalUseAuthority,
    grants: Arc<dyn AgentdFinalUseGrantProvider>,
    feedback: RegisteredSoftwareFeedbackV1,
    claimed: Mutex<bool>,
}

pub(crate) struct PreparedRegisteredVerificationV1 {
    pub(crate) request: RegisteredSoftwareActionRequestV1,
    pub(crate) plan: Arc<RegisteredVerificationPlanV1>,
    pub(crate) prediction: RegisteredProgramPerceptionV1,
    pub(crate) original: NativeTerminalDecisionV1,
    pub(crate) learning: Arc<IntuitionPolicyLearningSink>,
    pub(crate) decision_event: Digest32,
    pub(crate) ledger_binding: Digest32,
    clock: Arc<dyn AuthorityClock>,
    expires: u64,
}

impl PreparedRegisteredVerificationV1 {
    pub(crate) fn require_live_clock(&self) -> SemanticPredictionResultV1<()> {
        if self.clock.now_unix_ms()? >= self.expires {
            return Err("original independent verification controller expired".into());
        }
        Ok(())
    }
    pub(crate) fn require_current_decision(
        &self,
        writer: &LedgerWriter,
    ) -> SemanticPredictionResultV1<()> {
        self.require_live_clock()?;
        let history = writer
            .historical_decision_receipt(
                self.original.predecessor,
                &self.original.decision,
                &self.original.evidence,
            )?
            .ok_or("independent verification lost its original acknowledged Decision")?;
        if history.state != HistoricalAppendStateV1::WitnessAcknowledged
            || history.ledger_binding_digest != self.ledger_binding
            || history.append.event_digest != self.decision_event
        {
            return Err("independent verification original Decision owner changed".into());
        }
        writer.verify_active_decision_binding(
            &self.original.decision.record_id,
            &self.original.decision.episode_id,
        )?;
        Ok(())
    }
}

impl RegisteredVerificationControllerV1 {
    pub fn new(
        plan: Arc<RegisteredVerificationPlanV1>,
        generator: Arc<dyn RegisteredVerificationGeneratorV1>,
        outcomes: Arc<RegisteredSoftwareOutcomeOwnerV1>,
        final_use: FinalUseAuthority,
        grants: Arc<dyn AgentdFinalUseGrantProvider>,
        feedback: Arc<ObservedGoalErrorFeedbackConsumerV1>,
    ) -> SemanticPredictionResultV1<Self> {
        outcomes.require_feedback_owner(&feedback)?;
        outcomes.require_independent_subject(&plan.intent.subject)?;
        Ok(Self {
            plan,
            generator,
            outcomes,
            final_use,
            grants,
            feedback: RegisteredSoftwareFeedbackV1::ObservedGoalError(feedback),
            claimed: Mutex::new(false),
        })
    }

    /// The source receiver belongs to this exact Outcome owner. This branch
    /// invokes no legacy model, fitting consumer or selected-policy adoption.
    pub fn for_native_reception(
        plan:Arc<RegisteredVerificationPlanV1>,generator:Arc<dyn RegisteredVerificationGeneratorV1>,
        outcomes:Arc<RegisteredSoftwareOutcomeOwnerV1>,final_use:FinalUseAuthority,
        grants:Arc<dyn AgentdFinalUseGrantProvider>,receiver:Arc<crate::RegisteredProgramReceptionOwnerV1>,
    ) -> SemanticPredictionResultV1<Self> {
        receiver.require_original_owner(&outcomes)?;
        outcomes.require_independent_subject(&plan.intent.subject)?;
        Ok(Self {plan,generator,outcomes,final_use,grants,feedback:RegisteredSoftwareFeedbackV1::NativeOriginalReception(receiver),claimed:Mutex::new(false)})
    }

    fn prepare(
        &self,
        prediction: RegisteredProgramPerceptionV1,
    ) -> SemanticPredictionResultV1<PreparedRegisteredVerificationV1> {
        prediction.require_plan(&self.plan)?;
        let clock = self.outcomes.original_clock();
        let now = clock.now_unix_ms()?;
        let decision=original_fixed_decision(&self.plan,prediction.source_digest(),&self.generator.principal())?;
        let support=decision.support_digest;
        let evidence = self.generator.sign_decision(&decision, now)?;
        let (original, history) =
            self.outcomes
                .learning
                .with_writer(|writer| -> SemanticPredictionResultV1<_> {
                    let predecessor = writer.snapshot()?.head_digest;
                    writer.append_decision(
                        predecessor,
                        decision.clone(),
                        &evidence,
                        clock.now_unix_ms()?,
                    )?;
                    let history = writer
                        .historical_decision_receipt(predecessor, &decision, &evidence)?
                        .ok_or("original independent Decision not acknowledged")?;
                    if history.state != HistoricalAppendStateV1::WitnessAcknowledged {
                        return Err("original independent Decision not durable".into());
                    }
                    Ok((
                        NativeTerminalDecisionV1 {
                            predecessor,
                            decision,
                            evidence,
                        },
                        history,
                    ))
                })??;
        let evidence=prediction.candidate_evidence("program.left")?;
        let request = RegisteredSoftwareActionRequestV1 {
            schema: "hepta.registered-software-action.v1".into(),
            run_id: self.plan.intent.run_id.clone(),
            action_id: format!("registered-verification:{support}"),
            episode_id: self.plan.intent.episode_id.clone(),
            candidate_id: "program.left".into(),
            public_evidence_sha256: evidence.to_string(),
            policy_receipt_sha256: history.append.event_digest.to_string(),
        };
        Ok(PreparedRegisteredVerificationV1 {
            request,
            plan: self.plan.clone(),
            prediction,
            original,
            learning: self.outcomes.learning.clone(),
            decision_event: history.append.event_digest,
            ledger_binding: history.ledger_binding_digest,
            clock,
            expires: now
                .checked_add(60_000)
                .ok_or("independent controller expiry overflow")?,
        })
    }

    /// One bounded actual actor invocation followed by the original Observer,
    /// ledger, Memory route and separately admitted research fit. Every effect
    /// crosses the existing FinalUse fence; a partial attempt never redispatches.
    pub async fn execute_once(
        &self,
        prediction: SoftwarePredictionObservationV1,
    ) -> SemanticPredictionResultV1<serde_json::Value> {
        self.execute_perception(RegisteredProgramPerceptionV1::Legacy(prediction)).await
    }

    /// One actual frozen-feature program transaction. Only the native original
    /// reception branch is legal; a raw feature vector is not a legacy model.
    pub async fn execute_frozen_features_once(&self,features:FrozenSoftwareFeaturesV1) -> SemanticPredictionResultV1<serde_json::Value> {
        if !matches!(&self.feedback,RegisteredSoftwareFeedbackV1::NativeOriginalReception(_)) {
            return Err("frozen-feature verification requires its original native reception owner".into());
        }
        self.execute_perception(RegisteredProgramPerceptionV1::Frozen(features)).await
    }

    async fn execute_perception(&self,prediction:RegisteredProgramPerceptionV1) -> SemanticPredictionResultV1<serde_json::Value> {
        {
            let mut claimed = self
                .claimed
                .lock()
                .map_err(|_| "independent verification owner poisoned")?;
            if *claimed {
                return Err("independent verification was already attempted; recover original evidence only".into());
            }
            *claimed = true;
        }
        let action = self.prepare(prediction)?;
        let request = public_canonical_bytes(&serde_json::to_value(&action.request)?)?;
        let basis = self.plan.basis();
        let binding = FinalUseBinding {
            subject_id: self.plan.intent.subject.to_string(),
            destination_id: format!("registered-pure-software:{}", basis.workload()),
            request_sha256: Digest32::of_bytes(&request).into_array(),
            scope_sha256: basis.effect_scope().into_array(),
            payload_sha256: action
                .request
                .public_evidence_sha256
                .parse::<Digest32>()?
                .into_array(),
        };
        let staged = stage_registered_process(
            &self.plan.config,
            RegisteredProcessSourceV1 {
                request: &action.request,
                binding: &binding,
                semantic: action.prediction.source_bytes(),
                basis,
                provenance: &self.plan.bytes,
                sources: &self.plan.intent.sources,
            },
        )?;
        let path = self
            .plan
            .config
            .attempts_root
            .join(Digest32::of_bytes(&request).to_string());
        write_new(
            &path.join("original-decision-payload.bin"),
            &decision_signing_payload_v2(&action.original.decision)?,
        )?;
        write_new(
            &path.join("original-generator-evidence-payload.bin"),
            &action.original.evidence.signing_bytes(),
        )?;
        write_new(
            &path.join("original-generator-signature.bin"),
            &action.original.evidence.signature,
        )?;
        let grant = self.grants.signed_grant(&binding)?;
        staged.record_grant(&grant)?;
        let token = claim_final_use(&self.final_use, &grant, &binding)?;
        let pending =
            dispatch_final_use_with_witness(&self.final_use, token, &binding, |witness| {
                action
                    .learning
                    .try_with_writer(|writer| -> SemanticPredictionResultV1<_> {
                        action.require_current_decision(writer)?;
                        staged.spawn(witness)
                    })?
            })?
            .0?;
        let observed = tokio::task::spawn_blocking(move || pending.wait()).await??;
        let captured = self
            .outcomes
            .record_independent_verification(&action, &observed)
            .await?;
        let route = serde_json::json!({ "schema":"hepta.agentd.observed-program-feedback-route.v1", "request_sha256":Digest32::of_bytes(&request).to_string(),
            "authority":"descriptive-original-source-only", "controller_source":"explicit-independent-registered-verification",
            "memory_id":captured.feedback_memory.as_ref().map(|m|m.id.memory_id.as_str()),
            "memory_revision":captured.feedback_memory.as_ref().map(|m|m.id.revision),
            "memory_content_sha256":captured.feedback_memory.as_ref().map(|m|Digest32::of_bytes(m.content.as_bytes()).to_string()),
            "relation_sha256":captured.relation_digest.to_string(),
            "outcome_event_sha256":captured.append.as_ref().map(|a|a.event_digest.to_string()),
            "outcome_chain_sha256":captured.append.as_ref().map(|a|a.chain_digest.to_string()) });
        write_new(
            &path.join("feedback-route.json"),
            &serde_json::to_vec(&route)?,
        )?;
        File::open(&path)?.sync_all()?;
        let research = match self
            .feedback
            .consume_original(&action.request, &captured)
            .await
        {
            Ok(receipt) => serde_json::to_value(receipt)?,
            Err(error) => {
                serde_json::json!({"status":"research_unavailable","authority":"NO_ADOPTION","reason":error.to_string(),"actual_outcome_preserved":true})
            }
        };
        write_new(
            &path.join("feedback-research.json"),
            &serde_json::to_vec(&research)?,
        )?;
        let report = serde_json::json!({ "schema":"hepta.independent-registered-verification-research-result.v1", "authority":"NO_ADOPTION",
            "controller_plan_sha256":self.plan.digest.to_string(), "request_sha256":Digest32::of_bytes(&request).to_string(),
            "actual_semantic_source_sha256":action.prediction.source_digest().to_string(), "actual_actor_source_sha256":observed.source_digest().to_string(),
            "actual_actor_goal_error":observed.goal_error(), "actual_actor_operation_id":observed.operation_id().map(|v|v.to_string()),
            "actual_actor_elapsed_nanos":observed.elapsed_nanos(), "original_outcome_route":route, "research":research,
            "learned_selector_used":false, "qwen_selected_policy_qualification":"HOLD", "independent_qualification_cases":0 });
        write_new(
            &path.join("independent-research-result.json"),
            &serde_json::to_vec(&report)?,
        )?;
        File::open(path)?.sync_all()?;
        Ok(report)
    }
}
