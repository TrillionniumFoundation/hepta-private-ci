//! One identity grammar for authenticated Objective and canonical run admission.
//! A process is launched at `spawn`; its ready Running lifecycle is `spawn + 1`.
//! Canonical ObjectiveStart body generation remains bound to the Running epoch.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentRunError;
use crate::RunSnapshot;
use crate::RuntimeComposition;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct AgentdRunEpochV1 {
    agent_id: String,
    spawn_generation: u64,
    current_generation: u64,
    fence_digest: Digest32,
}

impl AgentdRunEpochV1 {
    pub(crate) fn running(
        agent_id: &str,
        spawn_generation: u64,
        current_generation: u64,
    ) -> Result<Self, AgentRunError> {
        StableId::new(agent_id).map_err(|_| AgentRunError::InvalidIdentity("agent"))?;
        if spawn_generation == 0
            || spawn_generation.checked_add(/*rhs*/ 1) != Some(current_generation)
        {
            return Err(AgentRunError::InvalidGeneration);
        }
        Ok(Self {
            agent_id: agent_id.to_string(),
            spawn_generation,
            current_generation,
            fence_digest: objective_run_fence_digest(
                agent_id,
                spawn_generation,
                current_generation,
            ),
        })
    }

    pub(crate) const fn fence_digest(&self) -> Digest32 {
        self.fence_digest
    }

    pub(crate) fn validate_composition(
        &self,
        composition: &RuntimeComposition,
    ) -> Result<(), AgentRunError> {
        if composition.agent_id != self.agent_id
            || composition.agentd_generation != self.spawn_generation
        {
            return Err(AgentRunError::MixedSnapshot);
        }
        Ok(())
    }

    pub(crate) fn validate_snapshot(&self, snapshot: &RunSnapshot) -> Result<(), AgentRunError> {
        if snapshot.generation != self.current_generation
            || snapshot.fence_digest != self.fence_digest.to_string()
        {
            return Err(AgentRunError::MixedSnapshot);
        }
        Ok(())
    }
}

pub(crate) fn objective_run_fence_digest(
    agent_id: &str,
    spawn_generation: u64,
    current_generation: u64,
) -> Digest32 {
    let mut bytes = b"hepta:agentd:objective-fence:v1\0".to_vec();
    bytes.extend_from_slice(agent_id.as_bytes());
    bytes.extend_from_slice(&spawn_generation.to_be_bytes());
    bytes.extend_from_slice(&current_generation.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

/// Validated identity projection, not authentication or a grant. The product
/// host must still revalidate the durable record against live trust and Fleet.
pub(crate) struct AgentdRunStartV1 {
    pub(crate) snapshot: RunSnapshot,
    pub(crate) identity_digest: Digest32,
    pub(crate) deadline_unix_micros: u64,
}

impl AgentdRunStartV1 {
    pub(crate) fn from_record(
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
    ) -> Result<Self, AgentRunError> {
        use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;

        if record.objective_function_v1_digest.is_zero()
            || record.objective_function_v1_bytes.is_empty()
        {
            return Err(AgentRunError::InvalidRunStart(
                "canonical ObjectiveFunctionV1 identity",
            ));
        }
        if record.disposition != RunStartObjectiveDispositionV1::Compiled {
            return Err(AgentRunError::InvalidRunStart("objective disposition"));
        }
        if record.admission.authority.grants_any() {
            return Err(AgentRunError::InvalidRunStart("authority"));
        }
        let identity_digest = record
            .identity_digest()
            .map_err(|_| AgentRunError::InvalidRunStart("canonical record identity"))?;
        let deadline_ms = record
            .admission
            .deadline_unix_micros
            .checked_add(/*rhs*/ 999)
            .map(|value| value / 1_000)
            .ok_or(AgentRunError::ArithmeticOverflow)?;
        Ok(Self {
            snapshot: RunSnapshot {
                run_id: record.snapshot.run_id.to_string(),
                // Preserve the existing public projection; the complete record
                // identity is bound separately by the private run owner.
                request_digest: record.admission.admitted_source_digest.to_string(),
                objective_digest: record.snapshot.objective_digest.to_string(),
                body_digest: record.runtime_body_digest.to_string(),
                artifact_set_digest: record.snapshot.artifact_set_digest.to_string(),
                authority_epoch: record.snapshot.authority_epoch,
                generation: record.snapshot.generation,
                fence_digest: record.snapshot.fence_digest.to_string(),
                deadline_ms,
            },
            identity_digest,
            deadline_unix_micros: record.admission.deadline_unix_micros,
        })
    }
}
