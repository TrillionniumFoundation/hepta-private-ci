//! Authority-free DecisionCell split contract.
//!
//! This is a semantic plan, not a topology writer or a state/artifact owner.
//! It makes the information required for a cell split inspectable without
//! changing the older module-topology wire contract.  Large tensors, state
//! transforms and evaluation reports remain owned by their existing modules;
//! this record carries their typed policies and immutable digests.

use std::error::Error;
use std::fmt;

use crate::Digest32;
use crate::Generation;
use crate::StableId;

mod canonical;
mod runtime;
mod validation;

pub const MAX_CELL_SPLIT_CHILDREN_V1: usize = 64;

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub enum CellBundleModeV1 {
    SharedImmutable,
    CloneMutable,
    Reset,
    Distill,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub enum CellStateTransformKindV1 {
    Copy,
    Partition,
    Reset,
    Custom,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub enum CellCachePolicyV1 {
    Drop,
    Partition,
    Revalidate,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub enum CellInFlightPolicyV1 {
    Drain,
    Reassign,
    Cancel,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub enum CellRouteModeV1 {
    Exclusive,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub enum CellParentDispositionV1 {
    Retire,
    Quarantine,
    KeepShadow,
}

/// A state transformation applies to one owned state domain (recurrent state,
/// eligibility traces or optimizer state).  `mapping_digest` is required for
/// partition/custom transforms and identifies the executable mapping owned by
/// `neuron.runtime` or its explicitly admitted migration owner.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellStateTransformV1 {
    pub kind: CellStateTransformKindV1,
    pub source_schema_digest: Digest32,
    pub target_schema_digest: Digest32,
    pub mapping_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellStateSplitPlanV1 {
    pub recurrent: CellStateTransformV1,
    pub eligibility: CellStateTransformV1,
    pub optimizer: CellStateTransformV1,
    pub cache_policy: CellCachePolicyV1,
    pub in_flight_policy: CellInFlightPolicyV1,
    pub state_evidence_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBundleBindingV1 {
    pub child_cell_id: StableId,
    pub base_digest: Digest32,
    pub organ_adapter_digest: Digest32,
    pub cell_adapter_digest: Digest32,
    pub head_digest: Digest32,
    pub compatibility_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellBundleInheritanceV1 {
    pub base_mode: CellBundleModeV1,
    pub organ_adapter_mode: CellBundleModeV1,
    pub cell_adapter_mode: CellBundleModeV1,
    pub head_mode: CellBundleModeV1,
    pub compatibility_digest: Digest32,
    pub children: Vec<CellBundleBindingV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellChildV1 {
    pub child_cell_id: StableId,
    pub child_generation: Generation,
    pub child_scope_digest: Digest32,
    pub lineage_digest: Digest32,
    pub child_definition_digest: Digest32,
    pub child_bundle_digest: Digest32,
    pub dataset_partition_digest: Digest32,
    pub task_objective_digest: Digest32,
    pub route_predicate_digest: Digest32,
    pub fallback_route_digest: Digest32,
    pub route_mode: CellRouteModeV1,
}

/// Route and data partition evidence shared by a child cell.  The semantic
/// payload remains in the owning dataset/task/router registries; this record
/// binds the exact revisions that the split admission reviewed.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRoutePartitionV1 {
    pub dataset_partition_digest: Digest32,
    pub task_objective_digest: Digest32,
    pub route_predicate_digest: Digest32,
    pub fallback_route_digest: Digest32,
    pub route_mode: CellRouteModeV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellChildPortBindingV1 {
    pub child_cell_id: StableId,
    pub input_port_digest: Digest32,
    pub output_port_digest: Digest32,
    pub termination_port_digest: Digest32,
    pub compatibility_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellPortCompatibilityV1 {
    pub parent_input_port_digest: Digest32,
    pub parent_output_port_digest: Digest32,
    pub circuit_route_digest: Digest32,
    pub abi_digest: Digest32,
    pub children: Vec<CellChildPortBindingV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellResourceDeltaV1 {
    pub inference_latency_micros: u64,
    pub training_steps: u64,
    pub communication_bytes: u64,
    pub migration_bytes: u64,
    pub evaluation_steps: u64,
    pub resident_bytes: u64,
    pub checkpoint_bytes: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellParentRetirementPlanV1 {
    pub disposition: CellParentDispositionV1,
    pub drain_watermark_digest: Digest32,
    pub tombstone_digest: Digest32,
    pub deletion_lineage_digest: Digest32,
    pub rollback_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitEvaluationBindingV1 {
    pub no_change_baseline_id: StableId,
    pub evaluation_id: StableId,
    pub evaluator_id: StableId,
    pub evaluation_receipt_digest: Digest32,
    pub retention_receipt_digest: Digest32,
    pub negative_transfer_receipt_digest: Digest32,
    pub cost_receipt_digest: Digest32,
}

/// Complete semantic description of a cell split.  This record carries no
/// authority and cannot select, activate, publish or retire a cell by itself.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitV1 {
    pub split_id: StableId,
    pub proposer_id: StableId,
    pub evaluator_id: StableId,
    pub parent_cell_id: StableId,
    pub organ_id: StableId,
    pub parent_scope_digest: Digest32,
    pub predecessor_generation: Generation,
    pub successor_generation: Generation,
    pub parent_definition_digest: Digest32,
    pub parent_bundle_digest: Digest32,
    pub children: Vec<CellChildV1>,
    pub inheritance: CellBundleInheritanceV1,
    pub state: CellStateSplitPlanV1,
    pub ports: CellPortCompatibilityV1,
    pub resources: CellResourceDeltaV1,
    pub retirement: CellParentRetirementPlanV1,
    pub evaluation: CellSplitEvaluationBindingV1,
    pub rollback_predecessor_digest: Digest32,
    pub evidence_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellSplitContractErrorV1 {
    EmptyDigest(&'static str),
    EmptyId(&'static str),
    ChildCount,
    DuplicateChild(StableId),
    ChildOrder,
    ChildGenerationMismatch,
    ChildBinding(StableId),
    MissingChildBinding,
    PortBinding(StableId),
    MissingPortBinding,
    GenerationNotExactSuccessor,
    EvaluatorEqualsProposer,
    EvaluatorBindingMismatch,
    UnexpectedTransformDigest(&'static str),
    InvalidRoutePartition,
    InheritanceModeMismatch(&'static str),
    InvalidRetirementPlan,
    ResourceOverflow,
    RuntimeTopologyDigest,
}

impl fmt::Display for CellSplitContractErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for CellSplitContractErrorV1 {}
