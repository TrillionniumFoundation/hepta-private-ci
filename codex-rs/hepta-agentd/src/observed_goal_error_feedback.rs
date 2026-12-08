//! A bounded same-host consumer of the original Outcome route. It owns no
//! alternative source queue and cannot grant execution or adoption permission.

use super::ObservedGoalErrorModelV1;
use super::ObservedGoalErrorSourceOwnerV1;
use super::ObservedGoalErrorSourceReferenceV1;
use super::ObservedGoalErrorTrainingAttemptV1;
use super::ObservedGoalErrorUpdatePlanV1;
use super::train_observed_program_goal_error_v1;
use crate::HostCurrentCutMemoryV1;
use crate::IntuitionPolicyLearningSink;
use crate::RegisteredSoftwareActionRequestV1;
use crate::RegisteredSoftwareOutcomeReceiptV1;
use crate::SemanticPredictionResultV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_types::Digest32;
use serde::Serialize;
use std::sync::Arc;
use std::sync::Mutex;

/// An independently enrolled Evaluator signs the original owner's exact
/// snapshot payload. Implementations retain their own key; this consumer only
/// receives evidence that the existing ledger verifier must authenticate.
pub trait ObservedGoalErrorEvaluatorV1: Send + Sync {
    fn sign_original_snapshot(
        &self,
        payload: &[u8],
        now: u64,
    ) -> SemanticPredictionResultV1<SignedLearningEvidenceV1>;
}

pub struct ObservedGoalErrorFeedbackConfigV1 {
    pub run_id: String,
    pub parent: ObservedGoalErrorModelV1,
    pub original_checkpoint: Vec<u8>,
    pub freeze: DatasetFreezePlanV2,
    pub update: ObservedGoalErrorUpdatePlanV1,
    pub attempt: ObservedGoalErrorTrainingAttemptV1,
}

/// One explicitly configured observed-program fit, never an automatic retry
/// policy. A failed or interrupted admission consumes this host attempt too.
pub struct ObservedGoalErrorFeedbackConsumerV1 {
    source: Arc<ObservedGoalErrorSourceOwnerV1>,
    evaluator: Arc<dyn ObservedGoalErrorEvaluatorV1>,
    consumer: FederationConsumerAccess,
    model_admin: Arc<AuthorityLeaseRegistry>,
    config: ObservedGoalErrorFeedbackConfigV1,
    claimed: Mutex<bool>,
}

#[derive(Serialize)]
#[serde(tag = "status", rename_all = "snake_case")]
pub enum ObservedGoalErrorFeedbackReceiptV1 {
    NoBinaryOutcome,
    ResearchCompleted {
        request_sha256: String,
        completion_sha256: String,
        parent_sha256: String,
        candidate_sha256: String,
        candidate_parameters_sha256: String,
        dataset_sha256: String,
        source_postcheck_error: Option<String>,
        actual_elapsed_nanos: u128,
        measured: super::ObservedGoalErrorFitMeasurementsV1,
        authority: String,
    },
}

impl ObservedGoalErrorFeedbackConsumerV1 {
    pub fn new(
        config: ObservedGoalErrorFeedbackConfigV1,
        source: Arc<ObservedGoalErrorSourceOwnerV1>,
        evaluator: Arc<dyn ObservedGoalErrorEvaluatorV1>,
        consumer: FederationConsumerAccess,
        model_admin: Arc<AuthorityLeaseRegistry>,
    ) -> SemanticPredictionResultV1<Self> {
        config.parent.validate()?;
        config.update.validate()?;
        if !crate::cell_semantic_wire::identifier(&config.run_id)
            || config.original_checkpoint.len() > 1024 * 1024
            || Digest32::of_bytes(&config.original_checkpoint)
                != config.parent.original_checkpoint()?
            || consumer.agent_id() != source.memory.owner_agent_id()
            || config.freeze.inclusion_policy_digest
                != Digest32::of_bytes(super::model::RECIPE.as_bytes())
        {
            return Err(
                "exact original feedback host, parent, run and target recipe required".into(),
            );
        }
        Ok(Self {
            source,
            evaluator,
            consumer,
            model_admin,
            config,
            claimed: Mutex::new(false),
        })
    }

    pub(crate) fn require_original_owners(
        &self,
        memory: &Arc<HostCurrentCutMemoryV1>,
        learning: &Arc<IntuitionPolicyLearningSink>,
    ) -> SemanticPredictionResultV1<()> {
        if !Arc::ptr_eq(memory, &self.source.memory)
            || !Arc::ptr_eq(learning, &self.source.learning)
        {
            return Err("feedback consumer belongs to different original Memory or ledger".into());
        }
        Ok(())
    }

    /// Called only after the original source/Observer/ledger owner completed.
    /// No unobserved program row is created, and a scientific HOLD elsewhere
    /// cannot be upgraded by completing this separate research operation.
    pub async fn consume_original(
        &self,
        request: &RegisteredSoftwareActionRequestV1,
        receipt: &RegisteredSoftwareOutcomeReceiptV1,
    ) -> SemanticPredictionResultV1<ObservedGoalErrorFeedbackReceiptV1> {
        if request.run_id != self.config.run_id {
            return Err("feedback belongs to another configured run".into());
        }
        let Some(memory) = &receipt.feedback_memory else {
            if receipt.append.is_some() {
                return Err("acknowledged binary Outcome omitted its original route".into());
            }
            return Ok(ObservedGoalErrorFeedbackReceiptV1::NoBinaryOutcome);
        };
        let append = receipt
            .append
            .as_ref()
            .ok_or("original binary Outcome acknowledgement absent")?;
        let index: serde_json::Value = serde_json::from_str(&memory.content)?;
        let request_digest = Digest32::of_bytes(
            &crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(request)?)?,
        );
        if index["request_sha256"] != request_digest.to_string()
            || index["relation_sha256"] != receipt.relation_digest.to_string()
            || index["outcome_event_sha256"] != append.event_digest.to_string()
            || index["outcome_chain_sha256"] != append.chain_digest.to_string()
        {
            return Err("original feedback route differs from its acknowledged Outcome".into());
        }
        {
            let mut claimed = self
                .claimed
                .lock()
                .map_err(|_| "feedback attempt owner poisoned")?;
            if *claimed {
                return Err("original feedback host attempt already consumed; recover only".into());
            }
            *claimed = true;
        }
        let reference = ObservedGoalErrorSourceReferenceV1 {
            memory_id: memory.id.memory_id.clone(),
            revision: memory.id.revision,
            content_digest: Digest32::of_bytes(memory.content.as_bytes()),
        };
        let payload = self
            .source
            .freeze_signing_payload(&self.config.freeze)
            .await?;
        let signed = self
            .evaluator
            .sign_original_snapshot(&payload, self.source.clock.now_unix_ms()?)?;
        let dataset = self
            .source
            .prepare(
                &self.config.parent,
                &self.config.original_checkpoint,
                self.config.freeze.clone(),
                &signed,
                &[reference],
            )
            .await?;
        let attempt = ObservedGoalErrorTrainingAttemptV1 {
            attempt_id: self.config.attempt.attempt_id.clone(),
            model_lease_id: self.config.attempt.model_lease_id.clone(),
            directory: self.config.attempt.directory.clone(),
            lease_lifetime_ms: self.config.attempt.lease_lifetime_ms,
            replay_budget: self.config.attempt.replay_budget,
        };
        let execution = train_observed_program_goal_error_v1(
            &dataset,
            &self.config.parent,
            &self.config.update,
            &self.consumer,
            &self.model_admin,
            attempt,
        )
        .await?;
        let source_postcheck_error = execution
            .result
            .source_postcheck
            .err()
            .map(|error| error.to_string());
        let candidate = execution.result.outcome?;
        crate::cell_semantic_process::write_new(
            &self.config.attempt.directory.join("source-recovery.json"),
            dataset.recovery_descriptor(),
        )?;
        std::fs::File::open(&self.config.attempt.directory)?.sync_all()?;
        let cold = super::recover_observed_goal_error_candidate_v1(
            &self.config.attempt.directory,
            candidate.completion_digest(),
        )?;
        if cold.model() != candidate.model() || cold.measurements() != candidate.measurements() {
            return Err("actual completed feedback candidate failed exact cold recovery".into());
        }
        Ok(ObservedGoalErrorFeedbackReceiptV1::ResearchCompleted {
            request_sha256: request_digest.to_string(),
            completion_sha256: candidate.completion_digest().to_string(),
            parent_sha256: candidate.parent_digest().to_string(),
            candidate_sha256: candidate.model().digest()?.to_string(),
            candidate_parameters_sha256: candidate.model().numerical_digest().to_string(),
            dataset_sha256: candidate.dataset_digest().to_string(),
            source_postcheck_error,
            actual_elapsed_nanos: execution.elapsed_nanos,
            measured: candidate.measurements().clone(),
            authority: "NO_ADOPTION".into(),
        })
    }
}
