//! Bind host-owned invocation readers to the recorded RunStart configuration.

use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;

use super::AgentdIntelligenceInvocationV1;

impl AgentdIntelligenceInvocationV1 {
    /// Bind the original run's selected configuration and admission horizon.
    /// This digest is an identity, not authentication or selection authority.
    pub fn configuration_digest(record: &RunStartRecordV1) -> Digest32 {
        let snapshot = &record.snapshot;
        let run = snapshot.run_id.as_str().as_bytes();
        Digest32::of_parts(&[
            b"hepta.agentd.run-start-configuration.v1\0",
            &(run.len() as u64).to_be_bytes(),
            run,
            snapshot.objective_digest.as_array(),
            snapshot.hard_constraint_digest.as_array(),
            snapshot.preference_state_digest.as_array(),
            snapshot.model_tuple_digest.as_array(),
            snapshot.prompt_registry_digest.as_array(),
            snapshot.artifact_set_digest.as_array(),
            record.runtime_body_digest.as_array(),
            record.objective_function_v1_digest.as_array(),
            record.admission.profile_digest.as_array(),
            record.admission.admitted_source_digest.as_array(),
            record.authentication.signed_body_digest.as_array(),
            snapshot.fence_digest.as_array(),
            &snapshot.authority_epoch.to_be_bytes(),
            &snapshot.generation.to_be_bytes(),
            &record.admission.deadline_unix_micros.to_be_bytes(),
            &record.authentication.expires_at_ms.to_be_bytes(),
        ])
    }
}

#[cfg(test)]
#[path = "intelligence_ingress_authoritative_tests.rs"]
mod tests;
