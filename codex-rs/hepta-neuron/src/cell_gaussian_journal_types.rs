//! Numeric facts in the original Cell partition. These records are not policy
//! decisions, parameter-adoption receipts or effect capabilities.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellKernelFrontierV1;
use crate::CellKernelV1;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::GaussianPairwiseRequestV1;
use crate::cell_gaussian_checkpoint::CellGaussianTransitionV1;

/// Exact worker and admitted static archive selected by the host. Nonzero
/// hashes encode identity; the original artifact owner authenticates them.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellGaussianWorkerBindingV1 {
    pub worker_digest: Digest32,
    pub archive_digest: Digest32,
}

/// Complete model/state input is derived from the definition and current
/// checkpoint; no caller-supplied prior posterior enters this input.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianInputV1 {
    pub scope: CellScopeV1,
    pub operation_id: StableId,
    pub source_frontier: Digest32,
    pub objective_digest: Digest32,
    pub ndu_digest: Digest32,
    pub transition: CellGaussianTransitionV1,
    pub monotonic_micros: u64,
    pub deadline_micros: u64,
}

/// Retained intent. Clone permits observation, never another dispatch.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianAdmissionV1<K: CellKernelV1> {
    pub(crate) snapshot: CellOwnerSnapshotV1<K>,
    pub(crate) input: CellGaussianInputV1,
    pub(crate) semantic_digest: Digest32,
    pub(crate) invocation_digest: Digest32,
    pub(crate) request: GaussianPairwiseRequestV1,
    pub(crate) sequence: u64,
    pub(crate) admitted_at_micros: u64,
}

impl<K: CellKernelV1> CellGaussianAdmissionV1<K> {
    pub fn input(&self) -> &CellGaussianInputV1 {
        &self.input
    }
    pub fn request(&self) -> &GaussianPairwiseRequestV1 {
        &self.request
    }
    pub fn semantic_digest(&self) -> Digest32 {
        self.semantic_digest
    }
    pub fn invocation_digest(&self) -> Digest32 {
        self.invocation_digest
    }
    pub fn admitted_at_micros(&self) -> u64 {
        self.admitted_at_micros
    }

    pub(crate) fn frontier(&self, body: Digest32) -> CellKernelFrontierV1 {
        CellKernelFrontierV1 {
            scope: self.input.scope.digest(),
            objective: self.input.objective_digest,
            body,
            sequence: self.sequence,
            monotonic_micros: self.input.monotonic_micros,
        }
    }
}

/// Process-local single-use handle, minted after the original journal fsync and
/// witness. Recovery exposes admission readback, never this handle. Dropping it
/// leaves the original admission unresolved with its reserved capacity.
#[derive(Debug)]
pub struct CellGaussianDispatchV1<K: CellKernelV1> {
    pub(crate) admission: CellGaussianAdmissionV1<K>,
    pub(crate) worker_binding: CellGaussianWorkerBindingV1,
}

impl<K: CellKernelV1> CellGaussianDispatchV1<K> {
    pub fn admission(&self) -> &CellGaussianAdmissionV1<K> {
        &self.admission
    }
    pub fn worker_binding(&self) -> CellGaussianWorkerBindingV1 {
        self.worker_binding
    }
}

/// Observed worker costs. None is unknown, never an inferred zero. These fields
/// exclude prepare, persistence and final-use costs and confer no affordability.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianWorkerCostV1 {
    pub elapsed_micros: u64,
    pub cpu_micros: Option<u64>,
    pub peak_resident_bytes: Option<u64>,
}

/// Computational state only. All variants retain complete original output.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellGaussianDispositionV1 {
    Committed,
    Expired,
    Cancelled,
}

/// Private normal-return fact. Only the trusted original host port adapter
/// supplies it through journal readback; public decoded buffers alone cannot
/// call the public journal's state commit API.
#[derive(Clone, Eq, PartialEq)]
pub(crate) struct ReturnedGaussianWorkerV1 {
    pub invocation_digest: Digest32,
    pub request_digest: Digest32,
    pub worker_digest: Digest32,
    pub archive_digest: Digest32,
    pub completed_at_micros: u64,
    pub cost: CellGaussianWorkerCostV1,
    pub output: Box<[u8]>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianReceiptV1 {
    pub(crate) operation_id: StableId,
    pub(crate) semantic_digest: Digest32,
    pub(crate) scope: CellScopeV1,
    pub(crate) request_digest: Digest32,
    pub(crate) checkpoint_before: Digest32,
    pub(crate) checkpoint_after: Digest32,
    pub(crate) disposition: CellGaussianDispositionV1,
    pub(crate) returned: ReturnedGaussianWorkerV1,
    pub(crate) settled_at_micros: u64,
}

impl CellGaussianReceiptV1 {
    pub fn operation_id(&self) -> &StableId {
        &self.operation_id
    }
    pub fn semantic_digest(&self) -> Digest32 {
        self.semantic_digest
    }
    pub fn invocation_digest(&self) -> Digest32 {
        self.returned.invocation_digest
    }
    pub fn request_digest(&self) -> Digest32 {
        self.request_digest
    }
    pub fn worker_completed_at_micros(&self) -> u64 {
        self.returned.completed_at_micros
    }
    pub fn worker_binding(&self) -> CellGaussianWorkerBindingV1 {
        CellGaussianWorkerBindingV1 {
            worker_digest: self.returned.worker_digest,
            archive_digest: self.returned.archive_digest,
        }
    }
    pub fn disposition(&self) -> CellGaussianDispositionV1 {
        self.disposition
    }
    pub fn checkpoint_after(&self) -> Digest32 {
        self.checkpoint_after
    }
    pub fn cost(&self) -> &CellGaussianWorkerCostV1 {
        &self.returned.cost
    }
    pub fn returned_frame(&self) -> &[u8] {
        &self.returned.output
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl std::fmt::Debug for ReturnedGaussianWorkerV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("ReturnedGaussianWorkerV1")
            .field("invocation", &self.invocation_digest)
            .field("request", &self.request_digest)
            .field("worker", &self.worker_digest)
            .field("archive", &self.archive_digest)
            .field("completed_at_micros", &self.completed_at_micros)
            .field("cost", &self.cost)
            .field("output_bytes", &self.output.len())
            .field("output_digest", &Digest32::of_bytes(&self.output))
            .finish()
    }
}
