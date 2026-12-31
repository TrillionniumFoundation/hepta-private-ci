//! Preserve the actual Memory read and raw model observation while obtaining an
//! explicitly selected bounded value. Retained values grant no final-use lease;
//! the original physical path still repeats its final SQLite/authority gates.

use std::sync::Arc;
use std::sync::Weak;

use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use crate::AgentdError;
use crate::AgentdMemoryContextAdmissionV1;
use crate::CognitiveContextItem;
use crate::ObjectiveMemoryCandidatesV1;
use crate::PinnedCognitiveRanker;
use crate::PinnedMemoryContextValueOwnerV1;
use crate::cognitive_action_id;
use crate::cognitive_sensor_id;

use super::super::AgentdInitialMemorySourceV1;
use super::super::AgentdOwnedMemoryCandidatesV1;
use super::super::context::same_context_payload;
use super::super::unavailable;
use super::AgentdMemoryRankPredictionsV1;

/// Constructed only from the original owner-produced complete prediction group.
/// The policy keeps this observation beside the exact admissions in its OnceLock;
/// neither later admission reads nor issuer callbacks compute replacement scores.
pub struct AgentdMemoryContextValuesV1 {
    source: AgentdInitialMemorySourceV1,
    memory: ObjectiveMemoryCandidatesV1,
    model_pin: TabularPayloadPinV1,
    predictions: Vec<TabularOperatorPredictionV1>,
    expected_values: Vec<FixedQ32>,
    observed_unix_ms: u64,
    deadline_unix_ms: u64,
    ranker: Weak<PinnedCognitiveRanker>,
    value_owner: Weak<PinnedMemoryContextValueOwnerV1>,
}

fn current_ranker(
    source: &AgentdInitialMemorySourceV1,
) -> Result<Arc<PinnedCognitiveRanker>, AgentdError> {
    let state = source
        .owner
        .upgrade()
        .ok_or_else(|| unavailable("the original value source retired"))?;
    source.require_current(&state)?;
    state.require_objective_candidate_readiness()?;
    let ranker = state
        .cognitive_ranker
        .get()
        .cloned()
        .ok_or_else(|| unavailable("the original value model is unavailable"))?;
    ranker
        .require_identity(source.expected.owner(), source.expected.generation())
        .map_err(|error| unavailable(&error))?;
    Ok(ranker)
}

impl AgentdOwnedMemoryCandidatesV1 {
    pub fn observe_context_values(
        &self,
        predictions: &AgentdMemoryRankPredictionsV1,
        value_owner: &Arc<PinnedMemoryContextValueOwnerV1>,
    ) -> Result<AgentdMemoryContextValuesV1, AgentdError> {
        if !Weak::ptr_eq(&self.source.owner, &predictions.original.source.owner)
            || !Weak::ptr_eq(&self.source.owner, &predictions.current.source.owner)
            || self.source.expected != predictions.original.source.expected
            || self.source.expected != predictions.current.source.expected
            || self.response != predictions.original.response
            || !same_context_payload(&self.response, &predictions.current.response)
            || self.response.candidates.is_empty()
            || self.response.candidates.len() > 4
            || predictions.predictions().len() != self.response.candidates.len()
        {
            return Err(unavailable(
                "value input is not the complete original Memory/prediction observation",
            ));
        }
        let source_record = self.source.expected.record();
        let objective: Digest32 = self
            .response
            .input
            .objective_digest
            .parse::<Digest32>()
            .map_err(|error| unavailable(&format!("original value Objective: {error}")))?;
        let protocol: Digest32 = self
            .response
            .input
            .objective_protocol_digest
            .parse::<Digest32>()
            .map_err(|error| unavailable(&format!("original value Objective protocol: {error}")))?;
        if predictions.model_pin().objective_digest != objective
            || objective != source_record.snapshot.objective_digest
            || protocol != source_record.objective_function_v1_digest
            || value_owner.pin().objective_protocol_digest != protocol
            || value_owner.pin().task_digest != source_record.admission.intent_digest
            || self.response.query_sha256 != Digest32::of_bytes(self.query.as_bytes()).to_string()
        {
            return Err(unavailable(
                "value input names another signed task or exact Objective",
            ));
        }
        let sensor = cognitive_sensor_id(&self.query).map_err(|error| unavailable(&error))?;
        for (item, prediction) in self
            .response
            .candidates
            .iter()
            .zip(predictions.predictions())
        {
            let actual = CognitiveContextItem {
                memory_id: item.memory_id.clone(),
                revision: item.revision,
                content: item.content.clone(),
                content_sha256: item.content_sha256.clone(),
            };
            if Digest32::of_bytes(item.content.as_bytes()).to_string() != item.content_sha256
                || prediction.sensor_id != sensor
                || prediction.action_id
                    != cognitive_action_id(&actual).map_err(|error| unavailable(&error))?
            {
                return Err(unavailable(
                    "value rows changed the original Memory order or exact cell",
                ));
            }
        }
        let ranker = current_ranker(&self.source)?;
        if ranker
            .current_policy_digest(
                self.source.expected.owner(),
                self.source.expected.generation(),
            )
            .map_err(|error| unavailable(&error))?
            != predictions.model_pin().payload_digest
        {
            return Err(unavailable(
                "the original ranker pin changed before calibration",
            ));
        }
        let expected_values = value_owner
            .observe_values(
                self.source.expected.owner(),
                self.source.expected.generation(),
                source_record.admission.intent_digest,
                predictions.model_pin(),
                predictions.predictions(),
            )
            .map_err(|error| unavailable(&error))?;
        let clock = codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1::from_system_time(
            std::time::SystemTime::now(),
        )
        .map_err(|error| unavailable(&error.to_string()))?;
        let observed_unix_ms = clock.ledger_unix_millis();
        let deadline_unix_ms = self
            .source
            .admission_deadline_for_memory(self)?
            .min(value_owner.selection_deadline_unix_micros() / 1_000);
        if observed_unix_ms >= deadline_unix_ms {
            return Err(unavailable(
                "the original calibrated value deadline elapsed",
            ));
        }
        let observation = AgentdMemoryContextValuesV1 {
            source: self.source.clone(),
            memory: self.response.clone(),
            model_pin: predictions.model_pin().clone(),
            predictions: predictions.predictions().to_vec(),
            expected_values,
            observed_unix_ms,
            deadline_unix_ms,
            ranker: Arc::downgrade(&ranker),
            value_owner: Arc::downgrade(value_owner),
        };
        drop(ranker);
        observation.require_current()?;
        Ok(observation)
    }
}

impl AgentdMemoryContextValuesV1 {
    pub fn observed_unix_ms(&self) -> u64 {
        self.observed_unix_ms
    }
    pub fn deadline_unix_ms(&self) -> u64 {
        self.deadline_unix_ms
    }

    /// Advisory immutable values in the complete original Memory order. A host
    /// must retain this observation and use require_current_admissions on its plan.
    #[must_use]
    pub fn expected_values(&self) -> &[FixedQ32] {
        &self.expected_values
    }

    #[must_use]
    pub fn original_observation(&self) -> &ObjectiveMemoryCandidatesV1 {
        &self.memory
    }

    #[must_use]
    pub fn original_predictions(&self) -> &[TabularOperatorPredictionV1] {
        &self.predictions
    }

    #[must_use]
    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    fn require_current(&self) -> Result<(), AgentdError> {
        let ranker = current_ranker(&self.source)?;
        if !Weak::ptr_eq(&self.ranker, &Arc::downgrade(&ranker)) {
            return Err(unavailable("the original prediction owner changed"));
        }
        let owner = self
            .value_owner
            .upgrade()
            .ok_or_else(|| unavailable("the original calibration owner retired"))?;
        owner
            .require_identity(
                self.source.expected.owner(),
                self.source.expected.generation(),
            )
            .map_err(|error| unavailable(&error))?;
        if owner.pin().model_pin != self.model_pin
            || owner.pin().task_digest != self.source.expected.record().admission.intent_digest
            || owner.pin().objective_protocol_digest
                != self.source.expected.record().objective_function_v1_digest
        {
            return Err(unavailable("the retained calibrated-value binding changed"));
        }
        owner.revalidate().map_err(|error| unavailable(&error))?;
        let now = codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1::from_system_time(
            std::time::SystemTime::now(),
        )
        .map_err(|error| unavailable(&error.to_string()))?
        .ledger_unix_millis();
        if now < self.observed_unix_ms
            || now >= self.deadline_unix_ms
            || self.deadline_unix_ms > owner.selection_deadline_unix_micros() / 1_000
        {
            return Err(unavailable(
                "the retained calibrated value clock or deadline changed",
            ));
        }
        if ranker
            .current_policy_digest(
                self.source.expected.owner(),
                self.source.expected.generation(),
            )
            .map_err(|error| unavailable(&error))?
            != self.model_pin.payload_digest
        {
            return Err(unavailable("the original raw model is no longer current"));
        }
        drop(owner);
        drop(ranker);
        // Reacquire the original weak daemon after all external CURRENT reads.
        let current = current_ranker(&self.source)?;
        if !Weak::ptr_eq(&self.ranker, &Arc::downgrade(&current)) {
            return Err(unavailable(
                "the original prediction owner retired during revalidation",
            ));
        }
        Ok(())
    }

    /// Validate the retained values, never recompute or normalize them. The
    /// enclosing material owner separately validates classification/authority.
    pub fn require_current_admissions(
        &self,
        admissions: &[AgentdMemoryContextAdmissionV1],
    ) -> Result<(), AgentdError> {
        if admissions.len() != self.expected_values.len() {
            return Err(unavailable("the calibrated value population changed"));
        }
        let source: Digest32 = self
            .memory
            .candidate_receipt_digest
            .parse::<Digest32>()
            .map_err(|error| unavailable(&format!("original Memory receipt: {error}")))?;
        for ((admission, value), item) in admissions
            .iter()
            .zip(&self.expected_values)
            .zip(&self.memory.candidates)
        {
            if admission.expected_value != *value
                || admission.admission.item_id.as_str() != item.memory_id.as_str()
                || admission.admission.content_digest != Digest32::of_bytes(item.content.as_bytes())
                || admission.admission.source_digest != source
                || admission.admission.issued_unix_ms < self.observed_unix_ms
                || admission.admission.expires_unix_ms > self.deadline_unix_ms
            {
                return Err(unavailable(
                    "the material plan replaced a retained calibrated value or Memory record",
                ));
            }
        }
        self.require_current()
    }
}
