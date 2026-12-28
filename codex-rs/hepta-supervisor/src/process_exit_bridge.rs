//! Full observed-exit facts shared by the portable ownership journal and Unix ACK protocol.
//!
//! Version-2 ownership records remain byte-compatible. Version 3 records bind this
//! exact pre-state and successor before either protocol removes a lease or mutates
//! lifecycle state, so a missing secondary record never selects legacy recovery.

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AGENT_STATE_SCHEMA_VERSION;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentLifecycleState;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;

use crate::ProcessExit;
use crate::lease::ProcessLease;
use crate::legacy_process_exit_witness::ExitCleanup;
use crate::legacy_process_exit_witness::ProcessExitWitnessError;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ObservedExitBridge {
    pub runtime_generation: u64,
    pub expected: AgentLifecycleState,
    pub settled: AgentLifecycleState,
    pub already_fenced: bool,
    pub operation_sha256: String,
}

impl ObservedExitBridge {
    pub(crate) fn validate(
        &self,
        lease: &ProcessLease,
        exit: ProcessExit,
        cleanup: ExitCleanup,
    ) -> Result<(), ProcessExitWitnessError> {
        let fenced = self.already_fenced || self.expected.generation != self.runtime_generation;
        let mut successor = self.expected.clone();
        if let Some(target) = cleanup.lifecycle {
            successor.generation = successor.generation.checked_add(1).ok_or_else(|| {
                ProcessExitWitnessError::Invalid(
                    "observed-exit bridge generation overflow".to_owned(),
                )
            })?;
            successor.lifecycle = target;
        }
        let valid_transition = if self.expected == self.settled {
            fenced || self.expected.lifecycle == AgentLifecycle::Stopped
        } else {
            !fenced
                && matches!(
                    (self.expected.lifecycle, self.settled.lifecycle),
                    (
                        AgentLifecycle::Starting,
                        AgentLifecycle::Failed | AgentLifecycle::Stopped
                    ) | (AgentLifecycle::Running, AgentLifecycle::Failed)
                        | (
                            AgentLifecycle::Draining | AgentLifecycle::Failed,
                            AgentLifecycle::Stopped
                        )
                )
        };
        if self.runtime_generation < lease.spawn_generation
            || self.expected.schema_version != AGENT_STATE_SCHEMA_VERSION
            || self.settled.schema_version != AGENT_STATE_SCHEMA_VERSION
            || self.expected.agent_id != lease.agent_id
            || self.settled.agent_id != lease.agent_id
            || self.expected.generation != cleanup.generation
            || self.settled != successor
            || !valid_transition
        {
            return Err(ProcessExitWitnessError::Invalid(
                "observed-exit bridge does not bind its exact owner, pre-state and successor"
                    .to_owned(),
            ));
        }
        let bytes = serde_json::to_vec(&(
            "hepta.supervisor.observed-exit.operation.v1",
            1_u32,
            lease,
            self.runtime_generation,
            &self.expected,
            &self.settled,
            self.already_fenced,
            exit.success,
            exit.code,
        ))?;
        let expected = Sha256Digest::from_sha256_output(Sha256::digest(bytes));
        if self.operation_sha256 != expected.as_str() {
            return Err(ProcessExitWitnessError::DigestMismatch);
        }
        Ok(())
    }
}
