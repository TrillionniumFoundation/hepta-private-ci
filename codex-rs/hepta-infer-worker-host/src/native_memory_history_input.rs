//! Exact historical Native bytes for a later, independently authorized run.
//! This profile does not define features, utility units, calibration or training.
use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::AgentdIdentity;
use codex_hepta_agentd::AgentdMemoryCellHostObservationV1;
use codex_hepta_agentd::AgentdMemoryCellPlanV1;
use codex_hepta_agentd::AgentdMemoryCellRunBindingV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::build_legal_candidates;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::NativeObservedTurnV1;

const MAX_BYTES: usize = 65_536;
pub const NATIVE_HISTORICAL_MEMORY_INPUT_PROFILE_V1: &[u8] =
    b"hepta.native-history.memory-input.v1;HNHI0001;source32,turn32,current-scope32,current-objective32,current-run-u32be;u32be-length-sections;current-objective-function,old-objective-semantic,old-objective-function,old-canonical-handoff,old-native-source,actual-turn-start,actual-turn-completed,actual-settled-output;lossless;no-truncation";

/// A concrete source consumer. Fields cannot be hydrated from wire JSON.
/// The input descriptor itself grants no authority; the original selected
/// model and current RunStart owners still decide whether this input may run.
pub struct NativeHistoricalMemoryInputV1 {
    pub(super) record: RunStartRecordV1,
    pub(super) agent_id: AgentId,
    pub(super) spawn_generation: u64,
    pub(super) snapshot_digest: Digest32,
    pub(super) candidates_digest: Digest32,
    pub(super) history: NativeObservedTurnV1,
    pub(super) binding: AgentdMemoryCellRunBindingV1,
    plans: Vec<AgentdMemoryCellPlanV1>,
}

impl NativeHistoricalMemoryInputV1 {
    pub fn bind(
        history: NativeObservedTurnV1,
        identity: &AgentdIdentity,
        record: RunStartRecordV1,
        request: &CanonicalIntelligenceRunRequestV1,
        clock_epoch: Digest32,
        mut plans: Vec<AgentdMemoryCellPlanV1>,
    ) -> Result<Self, AgentdError> {
        let joined = history
            .canonical_history()
            .ok_or_else(|| failure("missing actual canonical history"))?;
        let source = history
            .intelligence_source()
            .ok_or_else(|| failure("missing actual settled source"))?;
        let old = joined.objective();
        let handoff = old
            .canonical_handoff()
            .ok_or_else(|| failure("missing original admission"))?;
        if history.owner() != &identity.agent_id
            || history.generation() != identity.spawn_generation
            || old.owner() != &identity.agent_id
            || old.generation() != identity.spawn_generation
            || source.observed_turn_digest() != history.digest()
            || joined.native_source_digest() != source.digest()
            || old.record().snapshot.run_id == record.snapshot.run_id
            || old.record().authentication.scope_digest != record.authentication.scope_digest
            || old.record().authentication.issuer_id != record.authentication.issuer_id
            || old.record().authentication.key_epoch != record.authentication.key_epoch
            || request.run_id != record.snapshot.run_id
            || request.snapshot.objective_digest() != record.snapshot.objective_digest
            || !(1..=16).contains(&plans.len())
        {
            return Err(failure(
                "historical owner, successor or source scope mismatch",
            ));
        }
        // The source already existed before this host call; no current-turn
        // result is used to construct that same run's pre-action observation.
        let frame = frame_bytes(
            joined.digest(),
            history.digest(),
            record.snapshot.run_id.as_str(),
            record.authentication.scope_digest,
            record.snapshot.objective_digest,
            &[
                &record.objective_function_v1_bytes,
                &old.record().objective_semantic_bytes,
                &old.record().objective_function_v1_bytes,
                handoff.payload_bytes(),
                source.payload(),
                history.request_payload(),
                history.terminal_payload(),
                history.output_payload(),
            ],
        )?;
        let declared = AgentdMemoryCellHostObservationV1::new(
            Digest32::of_bytes(NATIVE_HISTORICAL_MEMORY_INPUT_PROFILE_V1),
            joined.digest(),
            frame,
        )?;
        let agent = StableId::new(identity.agent_id.as_str()).map_err(failure)?;
        let candidates = build_legal_candidates(request.legal_candidates.clone())
            .map_err(failure)?
            .candidate_set_digest;
        for plan in &mut plans {
            plan.input.observation = declared.bytes().to_vec();
        }
        let frontier = AgentdMemoryCellRunBindingV1::source_frontier_with_host_observation(
            &record,
            &agent,
            request.snapshot.digest(),
            candidates,
            clock_epoch,
            &plans,
            &declared,
        )?;
        for plan in &mut plans {
            plan.input.source_frontier = frontier;
        }
        let binding = AgentdMemoryCellRunBindingV1::new_with_host_observation(
            record.clone(),
            agent,
            request.snapshot.digest(),
            candidates,
            clock_epoch,
            plans.clone(),
            declared,
        )?;
        Ok(Self {
            record,
            agent_id: identity.agent_id.clone(),
            spawn_generation: identity.spawn_generation,
            snapshot_digest: request.snapshot.digest(),
            candidates_digest: candidates,
            history,
            binding,
            plans,
        })
    }

    /// Supply these exact descriptors to the existing independent artifact
    /// publisher/selector. This accessor never signs or accepts a model.
    pub fn binding(&self) -> &AgentdMemoryCellRunBindingV1 {
        &self.binding
    }
    pub fn plans(&self) -> &[AgentdMemoryCellPlanV1] {
        &self.plans
    }
    pub fn historical_turn(&self) -> &NativeObservedTurnV1 {
        &self.history
    }
}

fn frame_bytes(
    source: Digest32,
    turn: Digest32,
    current_run: &str,
    current_scope: Digest32,
    current_objective: Digest32,
    sections: &[&[u8]; 8],
) -> Result<Vec<u8>, AgentdError> {
    let mut bytes = b"HNHI0001".to_vec();
    bytes.extend_from_slice(source.as_array());
    bytes.extend_from_slice(turn.as_array());
    bytes.extend_from_slice(current_scope.as_array());
    bytes.extend_from_slice(current_objective.as_array());
    append(&mut bytes, current_run.as_bytes())?;
    for section in sections {
        append(&mut bytes, section)?;
    }
    Ok(bytes)
}

fn append(bytes: &mut Vec<u8>, field: &[u8]) -> Result<(), AgentdError> {
    if bytes
        .len()
        .checked_add(4)
        .and_then(|n| n.checked_add(field.len()))
        .is_none_or(|n| n > MAX_BYTES)
    {
        return Err(failure("complete historical input exceeds 64 KiB"));
    }
    bytes.extend_from_slice(&(field.len() as u32).to_be_bytes());
    bytes.extend_from_slice(field);
    Ok(())
}

pub(super) fn failure(error: impl std::fmt::Display) -> AgentdError {
    AgentdError::Invalid(format!("native historical Memory input: {error}"))
}

#[cfg(test)]
#[path = "native_memory_history_input_tests.rs"]
mod tests;
