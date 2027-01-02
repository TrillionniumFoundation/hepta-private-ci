//! Explicit compatibility profile for caller-supplied scores and graph facts.
//!
//! The original source profile uses the distinct compat.portfolio.v1 receipt
//! domain. Root-level callers keep their existing portfolio.v1 encoding. These
//! shadow APIs grant no activation, dispatch or promotion authority.

use std::collections::BTreeSet;

use codex_hepta_kg::PromptFactorProjectionV1;

pub use crate::CandidateDecision;
pub use crate::CandidateDisposition;
pub use crate::Error;
pub use crate::GraphBoundPromptPortfolioReceipt;
pub use crate::OptimizationRequest;
pub use crate::PromptCandidate;
pub use crate::PromptPortfolioReceipt;
pub use crate::local_shadow;

const COMPAT_PORTFOLIO_RECEIPT_DOMAIN: &[u8] = b"hepta.prompt-optimizer.compat.portfolio.v1";

pub fn optimize(request: OptimizationRequest) -> Result<PromptPortfolioReceipt, Error> {
    #[cfg(feature = "hia-native")]
    {
        crate::optimize_with_native_factor_graph_constraints_profile(
            request,
            &BTreeSet::new(),
            &BTreeSet::new(),
            crate::native_portfolio_selection::PublicScope::Unconstrained,
            COMPAT_PORTFOLIO_RECEIPT_DOMAIN,
        )
    }
    #[cfg(not(feature = "hia-native"))]
    {
        crate::optimize_with_factor_graph_constraints_profile(
            request,
            &BTreeSet::new(),
            &BTreeSet::new(),
            COMPAT_PORTFOLIO_RECEIPT_DOMAIN,
        )
    }
}

pub fn optimize_with_factor_graph(
    request: OptimizationRequest,
    factor_graph: &PromptFactorProjectionV1,
) -> Result<GraphBoundPromptPortfolioReceipt, Error> {
    crate::graph::optimize_with_factor_graph_profile(
        request,
        factor_graph,
        COMPAT_PORTFOLIO_RECEIPT_DOMAIN,
    )
}
