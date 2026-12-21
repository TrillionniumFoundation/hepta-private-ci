//! The established read/abstain NDU policy applied to verified candidate bytes.
//!
//! This private type cannot be deserialized from a control request. Its only
//! producer is the real candidate reader after the store, rank policy and
//! Objective boundaries have passed. The policy measures delivered records and
//! bytes; it does not estimate task utility, invoke a model or grant final use.

use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::AgentId;
use codex_hepta_control_plane::ObservedContextPlanV1;
use codex_hepta_control_plane::ObservedContextV1;
use codex_hepta_control_plane::plan_observed_context;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::ObjectiveMemoryCandidatesV1;

use super::CognitiveContextError;

/// A single request's immutable delivery observation, not a ContextPlan lease.
#[derive(Debug)]
pub(crate) struct PlannedObjectiveCandidates {
    response: ObjectiveMemoryCandidatesV1,
    plan: ObservedContextPlanV1,
    observed_at_micros: u64,
    expires_at_micros: u64,
    observed_at: Instant,
}

impl PlannedObjectiveCandidates {
    /// The state owner calls this only after its final live-owner revalidation.
    /// Consuming this value does not publish an ACK, run or learning exposure.
    pub(crate) fn into_response(
        self,
    ) -> Result<ObjectiveMemoryCandidatesV1, CognitiveContextError> {
        let now = now_micros()?;
        if now < self.observed_at_micros
            || now >= self.expires_at_micros
            || self.observed_at.elapsed()
                >= Duration::from_micros(self.expires_at_micros - self.observed_at_micros)
        {
            return Err(CognitiveContextError::ReadUnavailable(
                "candidate delivery observation expired".to_string(),
            ));
        }
        let bytes = serde_json::to_vec(&self.response)
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?;
        if bytes.len() > crate::MAX_COGNITIVE_CONTEXT_BYTES
            || Digest32::of_bytes(&bytes) != self.plan.context_digest
            || self.plan.evaluation.plan.authority().grants_any()
            || (!self.plan.read_allowed && !self.response.candidates.is_empty())
        {
            return Err(CognitiveContextError::ReadUnavailable(
                "candidate delivery plan does not admit these observation bytes".to_string(),
            ));
        }
        tracing::debug!(
            delivery_plan_receipt = %self.plan.evaluation.plan.receipt_digest(),
            verified_items = self.response.candidates.len(),
            read_allowed = self.plan.read_allowed,
            "Objective candidate delivery evaluated"
        );
        Ok(self.response)
    }
}

/// Apply the existing, fixed verified-context-delivery policy. The host supplies
/// the actual selected-read digests; no caller supplies utility or model data.
pub(super) fn plan_verified_delivery(
    response: ObjectiveMemoryCandidatesV1,
    owner: &AgentId,
    body_generation: u64,
    snapshot_digest: Digest32,
    selected_read_digest: Digest32,
) -> Result<PlannedObjectiveCandidates, CognitiveContextError> {
    if response.input.owner_agent_id != owner.as_str()
        || response.input.spawn_generation != body_generation
        || response.memory_snapshot_digest != snapshot_digest.to_string()
        || response.memory_read_receipt_digest != selected_read_digest.to_string()
        || !(1..=4).contains(&response.requested_limit)
        || response.candidates.len() > usize::from(response.requested_limit)
        || usize::try_from(response.maximum_response_bytes).ok()
            != Some(crate::MAX_COGNITIVE_CONTEXT_BYTES)
        || response.request_digest
            != response
                .recompute_request_digest()
                .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?
        || response.candidate_receipt_digest
            != response
                .recompute_candidate_receipt()
                .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?
    {
        return Err(CognitiveContextError::ReadUnavailable(
            "candidate delivery input differs from the verified host read".to_string(),
        ));
    }
    let bytes = serde_json::to_vec(&response)
        .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?;
    if bytes.len() > crate::MAX_COGNITIVE_CONTEXT_BYTES {
        return Err(CognitiveContextError::ReadUnavailable(
            "candidate delivery exceeds the response bound".to_string(),
        ));
    }
    let observed_at = Instant::now();
    let observed_at_micros = now_micros()?;
    let deadline_micros = response
        .input
        .deadline_unix_ms
        .checked_mul(1000)
        .ok_or_else(|| {
            CognitiveStoreError::Invalid("candidate delivery deadline overflow".to_string())
        })?;
    let expires_at_micros = observed_at_micros
        .checked_add(1_000_000)
        .ok_or_else(|| {
            CognitiveStoreError::Invalid("candidate delivery expiry overflow".to_string())
        })?
        .min(deadline_micros);
    let plan = plan_observed_context(ObservedContextV1 {
        owner_id: StableId::new(owner.as_str())
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?,
        body_generation: Generation::new(body_generation)
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?,
        source_snapshot_digest: snapshot_digest,
        read_digest: selected_read_digest,
        verified_item_count: u32::try_from(response.candidates.len())
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?,
        encoded_context: &bytes,
        maximum_context_bytes: response.maximum_response_bytes,
        observed_at_micros,
        expires_at_micros,
    })
    .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))?;
    Ok(PlannedObjectiveCandidates {
        response,
        plan,
        observed_at_micros,
        expires_at_micros,
        observed_at,
    })
}

fn now_micros() -> Result<u64, CognitiveContextError> {
    u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))?
            .as_micros(),
    )
    .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()).into())
}
