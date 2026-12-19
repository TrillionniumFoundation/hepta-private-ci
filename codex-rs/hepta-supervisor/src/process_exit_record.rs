//! Exact launch and exit facts, independent of the canonical restart budget.
use super::ProcessExitWitnessError;
use crate::ProcessExit;
use crate::ProcessIdentity;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::ReleaseId;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub(crate) enum ProcessExitWitnessPhase {
    LaunchPrepared,
    OwnerBound,
    LeasePublished,
    ExitObserved,
    Completed,
    AbortedBeforeOwner,
}
impl ProcessExitWitnessPhase {
    pub(crate) fn terminal(self) -> bool {
        matches!(self, Self::Completed | Self::AbortedBeforeOwner)
    }
}
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub(crate) enum ProcessExitObservationKind {
    PolledExit,
    ExactIdentityMissing,
}
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ExitCleanup {
    pub generation: u64,
    // None means the exact owner was fenced: never mutate a newer lifecycle.
    pub lifecycle: Option<AgentLifecycle>,
}
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct DurableProcessExitWitness {
    schema_version: u32,
    pub agent_id: AgentId,
    pub spawn_generation: u64,
    pub release_id: ReleaseId,
    pub process_identity: Option<ProcessIdentity>,
    pub phase: ProcessExitWitnessPhase,
    pub observation_kind: Option<ProcessExitObservationKind>,
    exit_success: Option<bool>,
    exit_code: Option<i32>,
    pub cleanup: Option<ExitCleanup>,
    pub operation_sha256: Sha256Digest,
    pub record_sha256: Sha256Digest,
}
impl DurableProcessExitWitness {
    pub(super) fn prepared(
        agent_id: AgentId,
        spawn_generation: u64,
        release_id: ReleaseId,
    ) -> Result<Self, ProcessExitWitnessError> {
        let mut value = Self {
            // v2 binds the cleanup CAS generation. Never infer it for v1 records.
            schema_version: 2,
            agent_id,
            spawn_generation,
            release_id,
            process_identity: None,
            phase: ProcessExitWitnessPhase::LaunchPrepared,
            observation_kind: None,
            exit_success: None,
            exit_code: None,
            cleanup: None,
            operation_sha256: Sha256Digest::for_bytes(b"pending"),
            record_sha256: Sha256Digest::for_bytes(b"pending"),
        };
        value.operation_sha256 = value.operation_digest()?;
        value.seal()
    }
    pub(super) fn seal(mut self) -> Result<Self, ProcessExitWitnessError> {
        self.record_sha256 = self.record_digest()?;
        self.validate()?;
        Ok(self)
    }
    pub(super) fn observed(
        mut self,
        kind: ProcessExitObservationKind,
        exit: ProcessExit,
        cleanup: ExitCleanup,
    ) -> Result<Self, ProcessExitWitnessError> {
        self.phase = ProcessExitWitnessPhase::ExitObserved;
        self.observation_kind = Some(kind);
        self.exit_success = Some(exit.success);
        self.exit_code = exit.code;
        self.cleanup = Some(cleanup);
        self.seal()
    }
    pub(super) fn validate(&self) -> Result<(), ProcessExitWitnessError> {
        let no_exit = self.observation_kind.is_none()
            && self.exit_success.is_none()
            && self.exit_code.is_none()
            && self.cleanup.is_none();
        let valid_state = match self.phase {
            ProcessExitWitnessPhase::LaunchPrepared
            | ProcessExitWitnessPhase::AbortedBeforeOwner => {
                self.process_identity.is_none() && no_exit
            }
            ProcessExitWitnessPhase::OwnerBound | ProcessExitWitnessPhase::LeasePublished => {
                self.process_identity.is_some() && no_exit
            }
            ProcessExitWitnessPhase::ExitObserved | ProcessExitWitnessPhase::Completed => {
                self.process_identity.is_some()
                    && self.observation_kind.is_some()
                    && self.exit_success.is_some()
                    && self.cleanup.is_some_and(|cleanup| {
                        cleanup.generation >= self.spawn_generation
                            && matches!(
                                cleanup.lifecycle,
                                None | Some(AgentLifecycle::Stopped | AgentLifecycle::Failed)
                            )
                    })
                    && (self.observation_kind
                        != Some(ProcessExitObservationKind::ExactIdentityMissing)
                        || (self.exit_success == Some(false) && self.exit_code.is_none()))
            }
        };
        if self.schema_version != 2 || self.spawn_generation == 0 || !valid_state {
            return Err(ProcessExitWitnessError::Invalid(
                "process exit phase or bounded ownership facts are invalid".to_string(),
            ));
        }
        if let Some(identity) = &self.process_identity {
            ProcessIdentity::new(identity.system_id(), identity.incarnation())
                .map_err(|error| ProcessExitWitnessError::Invalid(error.to_string()))?;
        }
        if self.operation_sha256 != self.operation_digest()?
            || self.record_sha256 != self.record_digest()?
        {
            return Err(ProcessExitWitnessError::DigestMismatch);
        }
        Ok(())
    }
    fn operation_digest(&self) -> Result<Sha256Digest, ProcessExitWitnessError> {
        let bytes = serde_json::to_vec(&(
            self.schema_version,
            &self.agent_id,
            self.spawn_generation,
            &self.release_id,
        ))?;
        Ok(Sha256Digest::from_sha256_output(Sha256::digest(
            [
                b"hepta-supervisor:process-exit-operation:v2".as_slice(),
                &bytes,
            ]
            .concat(),
        )))
    }
    fn record_digest(&self) -> Result<Sha256Digest, ProcessExitWitnessError> {
        let bytes = serde_json::to_vec(&(
            &self.operation_sha256,
            &self.process_identity,
            self.phase,
            self.observation_kind,
            self.exit_success,
            self.exit_code,
            self.cleanup,
        ))?;
        Ok(Sha256Digest::from_sha256_output(Sha256::digest(
            [
                b"hepta-supervisor:process-exit-record:v2".as_slice(),
                &bytes,
            ]
            .concat(),
        )))
    }
    pub(super) fn same_operation(
        &self,
        agent_id: &AgentId,
        spawn_generation: u64,
        release_id: &ReleaseId,
    ) -> bool {
        self.agent_id == *agent_id
            && self.spawn_generation == spawn_generation
            && self.release_id == *release_id
    }
    pub(crate) fn lease(&self) -> Result<ProcessLease, ProcessExitWitnessError> {
        let identity = self.process_identity.clone().ok_or_else(|| {
            ProcessExitWitnessError::Invalid("process exit witness has no exact owner".to_string())
        })?;
        Ok(ProcessLease {
            schema_version: PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: self.agent_id.clone(),
            spawn_generation: self.spawn_generation,
            release_id: self.release_id.clone(),
            identity,
        })
    }
    pub(crate) fn exit(&self) -> Option<ProcessExit> {
        self.exit_success.map(|success| ProcessExit {
            success,
            code: self.exit_code,
        })
    }
    pub(crate) fn matches_lease(&self, lease: &ProcessLease) -> bool {
        self.lease().is_ok_and(|expected| expected == *lease)
    }
}
