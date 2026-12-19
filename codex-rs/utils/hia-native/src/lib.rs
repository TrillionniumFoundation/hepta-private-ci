//! Safe slice boundary for admitted HIA native modules.
//!
//! The bridge owns the FFI calls. Domain crates retain their typed protocols
//! and can continue to forbid unsafe code. Every enabled symbol is linked by
//! the shared HIA build helper, which checks source and compiler identities.

use std::error::Error;
use std::fmt;

/// The memory limit of the locked borrowed-buffer execution profile.
const MAX_BUFFER_BYTES: usize = 1_048_576;

/// Identifies the borrowed buffer rejected before native execution.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeBuffer {
    Source,
    Output,
    Workspace,
}

/// An ABI failure, distinct from domain errors encoded in a valid reply.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeAbiError {
    BufferTooLarge { buffer: NativeBuffer, actual: usize },
    InvalidRequest,
    InsufficientBuffer,
    InvalidResult(u64),
}

impl fmt::Display for NativeAbiError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::BufferTooLarge { buffer, actual } => {
                write!(
                    formatter,
                    "{buffer:?} buffer has {actual} bytes; native limit is {MAX_BUFFER_BYTES}"
                )
            }
            Self::InvalidRequest => formatter.write_str("native module rejected the request frame"),
            Self::InsufficientBuffer => {
                formatter.write_str("native module requires a larger buffer")
            }
            Self::InvalidResult(value) => write!(
                formatter,
                "native module returned an invalid length or status: {value}"
            ),
        }
    }
}

impl Error for NativeAbiError {}

#[cfg(any(
    feature = "tabular-grid-lookup",
    feature = "knowledge-query-rules",
    feature = "automation-interval-math",
    feature = "supervisor-restart",
    feature = "memory-candidate-admission",
    feature = "artifact-lifecycle",
    feature = "ledger-validation",
    feature = "wire-negotiation",
    feature = "wire-frame",
    feature = "types-fixed",
    feature = "types-identity",
    feature = "wire-digest",
    feature = "operations-lease-snapshot",
    feature = "operations-claim-transition",
    feature = "memory-claim-transition",
    feature = "memory-outcome-transition",
    feature = "memory-recall-decision",
    feature = "objective-feasibility",
    feature = "objective-timestamp",
    feature = "cognitive-revision",
    feature = "cognitive-retrieval-rank",
    feature = "cognitive-learned-order",
    feature = "tabular-statistics",
    feature = "tabular-cell-bounds",
    feature = "cognitive-revalidation",
    feature = "context-selection",
    feature = "context-v1-selection",
    feature = "cognitive-context-delivery",
    feature = "ndu-pareto",
    feature = "ndu-scalarization",
    feature = "ndu-preference",
    feature = "ndu-aggregation",
    feature = "numeric-rescale",
    feature = "neuron-sparse",
    feature = "memory-cell-q12"
))]
mod borrowed;
#[cfg(feature = "wire-negotiation")]
mod wire;

#[cfg(feature = "wire-negotiation")]
pub use wire::wire_negotiation;

#[cfg(feature = "wire-frame")]
mod frame;
#[cfg(feature = "wire-frame")]
pub use frame::wire_frame;

#[cfg(feature = "types-fixed")]
mod fixed;
#[cfg(feature = "types-fixed")]
pub use fixed::types_fixed;

#[cfg(feature = "types-identity")]
mod identity;
#[cfg(feature = "types-identity")]
pub use identity::types_identity;

#[cfg(feature = "wire-digest")]
mod digest;
#[cfg(feature = "wire-digest")]
pub use digest::wire_digest;

#[cfg(feature = "operations-lease-snapshot")]
mod lease_snapshot;
#[cfg(feature = "operations-lease-snapshot")]
pub use lease_snapshot::operations_lease_snapshot;

#[cfg(feature = "operations-claim-transition")]
mod claim_transition;
#[cfg(feature = "operations-claim-transition")]
pub use claim_transition::operations_claim_transition;

#[cfg(feature = "memory-claim-transition")]
mod memory_claim_transition;
#[cfg(feature = "memory-claim-transition")]
pub use memory_claim_transition::memory_claim_transition;

#[cfg(feature = "memory-outcome-transition")]
mod memory_outcome_transition;
#[cfg(feature = "memory-outcome-transition")]
pub use memory_outcome_transition::memory_outcome_transition;

#[cfg(feature = "memory-recall-decision")]
mod memory_recall_decision;
#[cfg(feature = "memory-recall-decision")]
pub use memory_recall_decision::memory_recall_decision;

#[cfg(feature = "objective-feasibility")]
mod objective;
#[cfg(feature = "objective-feasibility")]
pub use objective::objective_feasibility;

#[cfg(feature = "objective-timestamp")]
mod objective_timestamp;
#[cfg(feature = "objective-timestamp")]
pub use objective_timestamp::objective_timestamp;

#[cfg(feature = "cognitive-revision")]
mod cognitive;
#[cfg(feature = "cognitive-revision")]
pub use cognitive::cognitive_revision;

#[cfg(feature = "cognitive-retrieval-rank")]
mod retrieval_rank;
#[cfg(feature = "cognitive-retrieval-rank")]
pub use retrieval_rank::cognitive_retrieval_rank;

#[cfg(feature = "cognitive-learned-order")]
mod learned_order;
#[cfg(feature = "cognitive-learned-order")]
pub use learned_order::cognitive_learned_order;

#[cfg(feature = "tabular-statistics")]
mod tabular_statistics;
#[cfg(feature = "tabular-statistics")]
pub use tabular_statistics::tabular_statistics;

#[cfg(feature = "tabular-cell-bounds")]
mod tabular_cell_bounds;
#[cfg(feature = "tabular-cell-bounds")]
pub use tabular_cell_bounds::tabular_cell_bounds;

#[cfg(feature = "cognitive-revalidation")]
mod revalidation;
#[cfg(feature = "cognitive-revalidation")]
pub use revalidation::cognitive_revalidation;

#[cfg(feature = "context-selection")]
mod context_selection;
#[cfg(feature = "context-selection")]
pub use context_selection::context_selection;

#[cfg(feature = "context-v1-selection")]
mod context_v1_selection;
#[cfg(feature = "context-v1-selection")]
pub use context_v1_selection::context_v1_selection;

#[cfg(feature = "cognitive-context-delivery")]
mod context_delivery;
#[cfg(feature = "cognitive-context-delivery")]
pub use context_delivery::cognitive_context_delivery;

#[cfg(feature = "ndu-pareto")]
mod ndu_pareto;
#[cfg(feature = "ndu-pareto")]
pub use ndu_pareto::ndu_pareto;

#[cfg(feature = "ndu-scalarization")]
mod ndu_scalarization;
#[cfg(feature = "ndu-scalarization")]
pub use ndu_scalarization::ndu_scalarization;

#[cfg(feature = "ndu-preference")]
mod ndu_preference;
#[cfg(feature = "ndu-preference")]
pub use ndu_preference::ndu_preference;

#[cfg(feature = "numeric-rescale")]
mod numeric_rescale;
#[cfg(feature = "numeric-rescale")]
pub use numeric_rescale::numeric_rescale;

#[cfg(feature = "supervisor-restart")]
mod supervisor_restart;
#[cfg(feature = "supervisor-restart")]
pub use supervisor_restart::supervisor_restart;

#[cfg(feature = "fd-transfer")]
pub mod fd_transfer;

#[cfg(feature = "neuron-sparse")]
mod neuron_sparse;
#[cfg(feature = "neuron-sparse")]
pub use neuron_sparse::neuron_sparse;

#[cfg(feature = "memory-cell-q12")]
mod memory_cell_q12;
#[cfg(feature = "memory-cell-q12")]
pub use memory_cell_q12::memory_cell_q12;

#[cfg(feature = "ndu-aggregation")]
mod ndu_aggregation;
#[cfg(feature = "ndu-aggregation")]
pub use ndu_aggregation::ndu_aggregation;

#[cfg(feature = "artifact-lifecycle")]
mod artifact_lifecycle;
#[cfg(feature = "artifact-lifecycle")]
pub use artifact_lifecycle::artifact_lifecycle;

#[cfg(feature = "ledger-validation")]
mod ledger_validation;
#[cfg(feature = "ledger-validation")]
pub use ledger_validation::ledger_validation;

#[cfg(feature = "memory-candidate-admission")]
mod memory_candidate_admission;
#[cfg(feature = "memory-candidate-admission")]
pub use memory_candidate_admission::memory_candidate_admission;

#[cfg(feature = "automation-interval-math")]
mod automation_interval_math;
#[cfg(feature = "automation-interval-math")]
pub use automation_interval_math::automation_interval_math;

#[cfg(feature = "knowledge-query-rules")]
mod knowledge_query_rules;
#[cfg(feature = "knowledge-query-rules")]
pub use knowledge_query_rules::knowledge_query_rules;

#[cfg(feature = "tabular-grid-lookup")]
mod tabular_grid_lookup;
#[cfg(feature = "tabular-grid-lookup")]
pub use tabular_grid_lookup::tabular_grid_lookup;
