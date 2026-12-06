//! Opt-in registered-owner provenance layered over the existing V2 verifier.
//!
//! The host-controlled registry remains the sole owner. Registering a relation
//! is governed metadata maintenance, not final-use admission or authenticated
//! numeric pair evidence. The V2 signature, actor separation and live admission
//! checks still run. Caller supplements must preserve the complete registered
//! baseline; their independent provenance remains the caller's obligation.

use super::*;
use codex_hepta_prompt_registry::PromptFactorGraphSourceV1;
use codex_hepta_types::AuthorityPosture;

#[path = "verified_registered_pipeline.rs"]
mod pipeline;
#[path = "verified_registered_receipt.rs"]
mod receipt;
#[path = "verified_registered_source.rs"]
mod source;

pub use pipeline::enumerate_registered_factors_v3;
pub use pipeline::exercise_registered_portfolio_v3;
pub use pipeline::price_registered_factors_v3;
pub use pipeline::select_registered_portfolio_v3;
pub use pipeline::verify_registered_prompt_candidates_v3;
pub use pipeline::verify_registered_selected_portfolio_v3;

/// Complete owner source captured only by live registry enumeration. This is
/// immutable evidence metadata, not execution authority or a public constructor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RegisteredPromptSourceContextV3 {
    factor_graph: PromptFactorGraphSourceV1,
    snapshot_digest: Digest32,
    candidate_receipt_digest: Digest32,
}

impl RegisteredPromptSourceContextV3 {
    #[must_use]
    pub fn factor_graph(&self) -> &PromptFactorGraphSourceV1 {
        &self.factor_graph
    }

    #[must_use]
    pub const fn snapshot_digest(&self) -> Digest32 {
        self.snapshot_digest
    }

    #[must_use]
    pub const fn candidate_receipt_digest(&self) -> Digest32 {
        self.candidate_receipt_digest
    }
}

/// Existing V2 enumeration sealed to its exact captured owner source.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RegisteredEnumeratedPromptCandidatesV3 {
    verified: VerifiedEnumeratedPromptCandidatesV2,
    source: RegisteredPromptSourceContextV3,
}

impl RegisteredEnumeratedPromptCandidatesV3 {
    #[must_use]
    pub fn canonical(&self) -> &EnumeratedPromptCandidatesV1 {
        self.verified.canonical()
    }

    #[must_use]
    pub const fn scope_digest(&self) -> Digest32 {
        self.verified.scope_digest()
    }

    #[must_use]
    pub fn source_context(&self) -> &RegisteredPromptSourceContextV3 {
        &self.source
    }
}

/// Authenticated V2 pricing with the original registered source retained.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RegisteredPricedPromptCandidatesV3 {
    verified: VerifiedPricedPromptCandidatesV2,
    source: RegisteredPromptSourceContextV3,
}

impl RegisteredPricedPromptCandidatesV3 {
    #[must_use]
    pub fn canonical(&self) -> &PricedPromptCandidatesV1 {
        self.verified.canonical()
    }

    #[must_use]
    pub fn source_context(&self) -> &RegisteredPromptSourceContextV3 {
        &self.source
    }
}

/// Versioned proposal checksum. Recomputing it does not create the private
/// verification context required to reopen a selection, or grant authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RegisteredPromptPortfolioReceiptV3 {
    pub registry_digest: Digest32,
    pub registry_snapshot_digest: Digest32,
    pub candidate_receipt_digest: Digest32,
    pub owner_source_digest: Digest32,
    pub owner_interaction_digest: Digest32,
    pub receipt_digest: Digest32,
    pub authority: AuthorityPosture,
}

/// Immutable V2 evidence lineage plus the complete V3 owner proposal binding.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RegisteredPromptPortfolioContextV3 {
    verified: PromptPortfolioVerificationContextV2,
    source: RegisteredPromptSourceContextV3,
    receipt: RegisteredPromptPortfolioReceiptV3,
}

impl RegisteredPromptPortfolioContextV3 {
    #[must_use]
    pub fn verified_context(&self) -> &PromptPortfolioVerificationContextV2 {
        &self.verified
    }

    #[must_use]
    pub fn source_context(&self) -> &RegisteredPromptSourceContextV3 {
        &self.source
    }
}

/// Registered selection accepted by both the unchanged V2 verifier and V3
/// owner/source validation. All construction goes through those verifiers.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RegisteredSelectedPromptPortfolioV3 {
    verified: VerifiedSelectedPromptPortfolioV2,
    context: RegisteredPromptPortfolioContextV3,
}

impl RegisteredSelectedPromptPortfolioV3 {
    #[must_use]
    pub fn canonical(&self) -> &SelectedPromptPortfolioV1 {
        self.verified.canonical()
    }

    #[must_use]
    pub fn context(&self) -> &RegisteredPromptPortfolioContextV3 {
        &self.context
    }

    #[must_use]
    pub fn receipt(&self) -> &RegisteredPromptPortfolioReceiptV3 {
        &self.context.receipt
    }
}

/// A final-use decision bound to the V3 owner proposal. It retains the original
/// V1 decision unchanged and grants no execution authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RegisteredPromptExerciseDecisionV3 {
    value: PromptExerciseDecisionV1,
    portfolio_receipt_digest: Digest32,
    receipt_digest: Digest32,
}

impl RegisteredPromptExerciseDecisionV3 {
    #[must_use]
    pub fn canonical(&self) -> &PromptExerciseDecisionV1 {
        &self.value
    }

    #[must_use]
    pub const fn portfolio_receipt_digest(&self) -> Digest32 {
        self.portfolio_receipt_digest
    }

    #[must_use]
    pub const fn receipt_digest(&self) -> Digest32 {
        self.receipt_digest
    }
}
