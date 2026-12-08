//! Explicit registered-fixture execution, not a renamed Read permission.
//! Preparation joins the original canonical observation to its sole durable
//! Decision owner. It confers no dispatch, Outcome, fitting or adoption rights.

use std::sync::Arc;

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_intuition::ProductionDispositionV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use crate::AgentdCellLearningObservationV1;
use crate::AgentdIdentity;
use crate::BoundedExecutionQualificationV1;
use crate::IntuitionPolicyLearningSink;
use crate::NativeTerminalDecisionV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::descriptive_calibrated_request_from_bytes_v1;

#[path = "registered_software_feedback.rs"]
mod feedback;
pub(crate) use feedback::RegisteredSoftwareFeedbackV1;

#[derive(Clone, Debug, Eq, PartialEq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RegisteredSoftwareActionRequestV1 {
    pub schema: String,
    pub run_id: String,
    pub action_id: String,
    pub episode_id: String,
    pub candidate_id: String,
    pub public_evidence_sha256: String,
    pub policy_receipt_sha256: String,
}

/// Constructed only from the real canonical producer and original ledger. The
/// private host handle cannot be fabricated by an action JSON descriptor.
pub struct PreparedRegisteredSoftwareActionV1 {
    pub(crate) request: RegisteredSoftwareActionRequestV1,
    pub(crate) binding: FinalUseBinding,
    pub(crate) learning: Arc<IntuitionPolicyLearningSink>,
    pub(crate) original: NativeTerminalDecisionV1,
    pub(crate) canonical_observation: AgentdCellLearningObservationV1,
    pub(crate) qualification_digest: Digest32,
    pub(crate) ledger_binding: Digest32,
    pub(crate) decision_event: Digest32,
}

/// Explicit host composition for a distinct registered-program execution
/// effect. Readiness describes evidence; only the separately supplied issuer
/// and live FinalUse authority can admit the exact staged program invocation.
pub struct RegisteredSoftwareExecutionHostV1 {
    pub(crate) process: Arc<crate::RegisteredSoftwareProcessV1>,
    pub(crate) final_use: codex_hepta_contracts::FinalUseAuthority,
    pub(crate) grants: Arc<dyn crate::AgentdFinalUseGrantProvider>,
    pub(crate) learning: Arc<IntuitionPolicyLearningSink>,
    pub(crate) outcomes: Arc<crate::RegisteredSoftwareOutcomeOwnerV1>,
    pub(crate) feedback: Option<RegisteredSoftwareFeedbackV1>,
}

impl RegisteredSoftwareExecutionHostV1 {
    pub fn new(
        process: Arc<crate::RegisteredSoftwareProcessV1>,
        final_use: codex_hepta_contracts::FinalUseAuthority,
        grants: Arc<dyn crate::AgentdFinalUseGrantProvider>,
        outcomes: Arc<crate::RegisteredSoftwareOutcomeOwnerV1>,
    ) -> Self {
        Self {
            process,
            final_use,
            grants,
            learning: Arc::clone(&outcomes.learning),
            outcomes,
            feedback: None,
        }
    }

    /// Optional, explicitly configured research fit after the actual Outcome.
    /// The original effect and selected-policy qualification are unchanged.
    pub fn with_observed_goal_error_feedback(
        mut self,
        feedback: Arc<crate::ObservedGoalErrorFeedbackConsumerV1>,
    ) -> SemanticPredictionResultV1<Self> {
        if self.feedback.is_some() {
            return Err("registered-program feedback owner already configured".into());
        }
        self.outcomes.require_feedback_owner(&feedback)?;
        self.feedback = Some(RegisteredSoftwareFeedbackV1::ObservedGoalError(feedback));
        Ok(self)
    }

    /// Receive complete original native feedback after the acknowledged Outcome.
    /// This specific source branch freezes no Dataset and grants no fitting.
    pub fn with_native_outcome_reception(
        mut self,
        receiver: Arc<crate::registered_software_outcome::RegisteredProgramReceptionOwnerV1>,
    ) -> SemanticPredictionResultV1<Self> {
        if self.feedback.is_some() {
            return Err("registered-program feedback owner already configured".into());
        }
        receiver.require_original_owner(&self.outcomes)?;
        self.feedback = Some(RegisteredSoftwareFeedbackV1::NativeOriginalReception(
            receiver,
        ));
        Ok(self)
    }
}

impl PreparedRegisteredSoftwareActionV1 {
    pub fn from_original_decision(
        identity: &AgentdIdentity,
        qualification: &BoundedExecutionQualificationV1,
        observation: AgentdCellLearningObservationV1,
        prediction: &SoftwarePredictionObservationV1,
        learning: Arc<IntuitionPolicyLearningSink>,
    ) -> SemanticPredictionResultV1<Self> {
        observation
            .input()
            .require_owner_run(identity, observation.run_id())?;
        let request =
            descriptive_calibrated_request_from_bytes_v1(observation.input().request_bytes())?;
        let qualified_winner = qualification.require_selected_policy_input(prediction, &request)?;
        let episode = qualification.registered_episode(prediction.request())?;
        let receipt = observation.policy();
        let original = receipt
            .original_decision()
            .cloned()
            .ok_or("actual canonical policy omitted its original append source")?;
        let ProductionDispositionV1::Selected(selected) = &receipt.decision.decision.disposition
        else {
            return Err(
                "registered program execution requires an actually selected canonical decision"
                    .into(),
            );
        };
        let Some((semantic_digest, semantic_bytes)) = observation.semantic_source() else {
            return Err("actual predecision semantic source is missing".into());
        };
        let activation = prediction
            .activations()
            .iter()
            .find(|value| value.candidate_id() == selected.as_str())
            .ok_or("selected program is absent from the actual semantic invocation")?;
        if selected != &qualified_winner
            || observation.owner() != &identity.agent_id
            || semantic_digest != prediction.source_digest()
            || semantic_bytes != prediction.source_bytes()
            || prediction.encoder() != qualification.encoder()
            || prediction.checkpoint_digest() != qualification.pins().checkpoint
            || prediction.implementation_digest() != qualification.implementation_digest()
            || request.objective_class_digest != qualification.objective_class_digest()
            || original.decision.episode_id != *observation.run_id()
            || original.decision.objective_digest != request.objective_digest
            || original.decision.policy_digest != request.policy_digest
            || original.decision.run_snapshot_digest
                != observation.input().canonical_snapshot_digest()
            || original.decision.selected_candidate_id != *selected
            || original.decision.record_id.as_str()
                != observation.input().expected_decision_record_id()
            || receipt.production_record_id.as_ref() != Some(&original.decision.record_id)
            || receipt.service_receipt_digest.is_zero()
        {
            return Err(
                "registered action differs from its actual original selected program".into(),
            );
        }
        let descriptor = RegisteredSoftwareActionRequestV1 {
            schema: "hepta.registered-software-action.v1".into(),
            run_id: observation.run_id().to_string(),
            action_id: format!("registered-program:{}", observation.digest()),
            episode_id: episode.into(),
            candidate_id: selected.to_string(),
            public_evidence_sha256: activation.evidence_digest().to_string(),
            policy_receipt_sha256: receipt.service_receipt_digest.to_string(),
        };
        let binding = FinalUseBinding {
            subject_id: identity.agent_id.to_string(),
            destination_id: format!("registered-pure-software:{}", qualification.pins().workload),
            request_sha256: Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(
                &descriptor,
            )?)?)
            .into_array(),
            scope_sha256: Digest32::of_parts(&[
                b"hepta.explicit-registered-fixture-program-execution.v1",
                qualification.source_digest().as_array(),
                qualification.pins().workload.as_array(),
            ])
            .into_array(),
            payload_sha256: activation.evidence_digest().into_array(),
        };
        let historical = learning.with_writer(|writer| -> SemanticPredictionResultV1<_> {
            let history = writer
                .historical_decision_receipt(
                    original.predecessor,
                    &original.decision,
                    &original.evidence,
                )?
                .ok_or("actual acknowledged decision missing from its original owner")?;
            if history.state != HistoricalAppendStateV1::WitnessAcknowledged
                || !receipt.learning.as_ref().is_some_and(|append| {
                    append.sequence == history.append.sequence
                        && append.event_digest == history.append.event_digest
                        && append.chain_digest == history.append.chain_digest
                })
            {
                return Err(
                    "original action decision lacks its exact durable acknowledgement".into(),
                );
            }
            writer.verify_active_decision_binding(
                &original.decision.record_id,
                &original.decision.episode_id,
            )?;
            Ok(history)
        })??;
        Ok(Self {
            request: descriptor,
            binding,
            learning,
            original,
            canonical_observation: observation,
            qualification_digest: qualification.source_digest(),
            ledger_binding: historical.ledger_binding_digest,
            decision_event: historical.append.event_digest,
        })
    }

    pub fn request(&self) -> &RegisteredSoftwareActionRequestV1 {
        &self.request
    }
    pub fn final_use_binding(&self) -> &FinalUseBinding {
        &self.binding
    }
    pub fn qualification_digest(&self) -> Digest32 {
        self.qualification_digest
    }
    pub fn original_observation(&self) -> &AgentdCellLearningObservationV1 {
        &self.canonical_observation
    }

    /// Called again immediately inside the existing final-use dispatch fence.
    pub(crate) fn require_current_decision(
        &self,
        writer: &LedgerWriter,
    ) -> SemanticPredictionResultV1<()> {
        let history = writer
            .historical_decision_receipt(
                self.original.predecessor,
                &self.original.decision,
                &self.original.evidence,
            )?
            .ok_or("original Decision disappeared")?;
        if history.state != HistoricalAppendStateV1::WitnessAcknowledged
            || history.ledger_binding_digest != self.ledger_binding
            || history.append.event_digest != self.decision_event
        {
            return Err("registered actor's original Decision owner changed".into());
        }
        writer.verify_active_decision_binding(
            &self.original.decision.record_id,
            &self.original.decision.episode_id,
        )?;
        Ok(())
    }
}
