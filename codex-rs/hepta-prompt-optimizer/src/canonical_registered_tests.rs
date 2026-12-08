use super::temporal::register_second_factor;
use super::*;

use codex_hepta_kg::build_prompt_factor_projection_v1;
use codex_hepta_prompt_registry::PromptFactorRelation;
use codex_hepta_prompt_registry::PromptFactorRelationKind;

use crate::verified::BoundPromptPairUtilityEvidenceV2;
use crate::verified::BoundPromptPricingEvidenceV2;
use crate::verified::RegisteredEnumeratedPromptCandidatesV3;
use crate::verified::RegisteredPricedPromptCandidatesV3;
use crate::verified::VerifiedPromptErrorV2;
use crate::verified::enumerate_registered_factors_v3;
use crate::verified::exercise_registered_portfolio_v3;
use crate::verified::price_registered_factors_v3;
use crate::verified::select_registered_portfolio_v3;
use crate::verified::verify_registered_prompt_candidates_v3;
use crate::verified::verify_registered_selected_portfolio_v3;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

#[path = "canonical_registered_candidate_tests.rs"]
mod candidates;
#[path = "canonical_registered_fixtures.rs"]
mod fixtures;
#[path = "canonical_registered_portfolio_tests.rs"]
mod portfolio;
#[path = "canonical_registered_source_tests.rs"]
mod source;

use fixtures::*;
