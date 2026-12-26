//! Compatibility names for the existing prompt proposal APIs.
//!
//! These aliases keep one implementation for each existing caller contract.

pub mod canonical_v1 {
    pub use crate::canonical::*;
}

pub mod legacy {
    pub use crate::CandidateDecision;
    pub use crate::CandidateDisposition;
    pub use crate::Error;
    pub use crate::OptimizationRequest;
    pub use crate::PromptCandidate;
    pub use crate::PromptPortfolioReceipt;
    pub use crate::optimize;
}

pub mod graph {
    pub use crate::GraphBoundPromptPortfolioReceipt;
    pub use crate::optimize_with_factor_graph;
}

pub use crate::local_shadow;
pub use graph::GraphBoundPromptPortfolioReceipt;
pub use graph::optimize_with_factor_graph;
pub use legacy::CandidateDecision;
pub use legacy::CandidateDisposition;
pub use legacy::Error;
pub use legacy::OptimizationRequest;
pub use legacy::PromptCandidate;
pub use legacy::PromptPortfolioReceipt;
pub use legacy::optimize;
