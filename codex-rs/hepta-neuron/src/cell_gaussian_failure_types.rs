//! A retained, already-waited original Child failure. Not an execution permit.
//! CPU/RSS remain optional; output buffers are captured prefixes, not claimed EOF.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellExecutionError;
use crate::CellGaussianWorkerBindingV1;
use crate::CellGaussianWorkerCostV1;
use crate::CellScopeV1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellGaussianChildTerminationV1 {
    ExitCode(u8),
    UnixSignal(u8),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellGaussianFailureReasonV1 {
    Cancelled,
    Deadline,
    Io,
    ChildExit,
    InvalidOutput,
}

/// Public observation data from the trusted original host port, not an
/// attestation or a journal write capability. The host must retain the same
/// invocation and prove wait/reap before supplying this value.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianWorkerFailureReadbackV1 {
    pub invocation_digest: Digest32,
    pub request_digest: Digest32,
    pub worker_digest: Digest32,
    pub archive_digest: Digest32,
    pub completed_at_micros: u64,
    pub cost: CellGaussianWorkerCostV1,
    pub child_pid: u32,
    pub termination: CellGaussianChildTerminationV1,
    pub reason: CellGaussianFailureReasonV1,
    pub cleanup_signal_sent: bool,
    pub stdout_prefix: Box<[u8]>,
    pub stderr_prefix: Box<[u8]>,
}

impl CellGaussianWorkerFailureReadbackV1 {
    pub(crate) fn validate(&self) -> Result<(), CellExecutionError> {
        if self.child_pid == 0
            || self.stdout_prefix.len() > crate::GAUSSIAN_PAIRWISE_FRAME_BYTES_V1 + 1
            || self.stderr_prefix.len() > 4097
            || matches!(
                self.termination,
                CellGaussianChildTerminationV1::UnixSignal(0)
            )
            || (self.reason == CellGaussianFailureReasonV1::ChildExit
                && self.termination == CellGaussianChildTerminationV1::ExitCode(0))
            || (self.reason == CellGaussianFailureReasonV1::InvalidOutput
                && self.termination != CellGaussianChildTerminationV1::ExitCode(0))
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct ReturnedGaussianFailureV1 {
    pub observation: CellGaussianWorkerFailureReadbackV1,
}

/// This original journal fact settles only a failed computation. It retains the
/// old checkpoint and grants no model-adoption, action or retry authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianFailureReceiptV1 {
    pub(crate) operation_id: StableId,
    pub(crate) semantic_digest: Digest32,
    pub(crate) scope: CellScopeV1,
    pub(crate) checkpoint_before: Digest32,
    pub(crate) returned: ReturnedGaussianFailureV1,
    pub(crate) settled_at_micros: u64,
}

impl CellGaussianFailureReceiptV1 {
    pub fn operation_id(&self) -> &StableId {
        &self.operation_id
    }
    pub fn semantic_digest(&self) -> Digest32 {
        self.semantic_digest
    }
    pub fn scope(&self) -> &CellScopeV1 {
        &self.scope
    }
    pub fn invocation_digest(&self) -> Digest32 {
        self.returned.observation.invocation_digest
    }
    pub fn request_digest(&self) -> Digest32 {
        self.returned.observation.request_digest
    }
    pub fn checkpoint_before(&self) -> Digest32 {
        self.checkpoint_before
    }
    pub fn checkpoint_after(&self) -> Digest32 {
        self.checkpoint_before
    }
    pub fn observation(&self) -> &CellGaussianWorkerFailureReadbackV1 {
        &self.returned.observation
    }
    pub fn cost(&self) -> &CellGaussianWorkerCostV1 {
        &self.returned.observation.cost
    }
    pub fn worker_binding(&self) -> CellGaussianWorkerBindingV1 {
        CellGaussianWorkerBindingV1 {
            worker_digest: self.returned.observation.worker_digest,
            archive_digest: self.returned.observation.archive_digest,
        }
    }
    pub fn settled_at_micros(&self) -> u64 {
        self.settled_at_micros
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}
