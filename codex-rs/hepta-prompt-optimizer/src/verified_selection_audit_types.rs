#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PromptPortfolioKindV1 {
    Intervention,
    NoIntervention,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PromptCandidateDispositionV1 {
    Selected,
    Dominated,
    Superseded,
    UnavailablePricing,
    NonPositiveMarginal,
    OverTokenBudget,
    SelectionLimit,
    HardConflict,
    PrerequisiteUnavailable,
    HeuristicExcluded,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PromptCandidateDecisionV1 {
    pub factor_id: StableId,
    pub disposition: PromptCandidateDispositionV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PromptSolverMethodV2 {
    ExactOracleEnumerationV1,
    GreedyWithOneTwoSwapV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PromptSolverTerminationV1 {
    ExactSearchComplete,
    NoImprovingMove,
    EvaluationBudgetExhausted,
    SelectionLimit,
    NoPositivePortfolio,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PromptPortfolioAuditV2 {
    pub portfolio_kind: PromptPortfolioKindV1,
    pub candidate_decisions: Vec<PromptCandidateDecisionV1>,
    pub graph_generation: u64,
    pub graph_generation_digest: Digest32,
    pub graph_source_snapshot_digest: Digest32,
    pub graph_profile_digest: Digest32,
    pub evidence_age_millis: u64,
    pub evidence_valid_until_unix_ms: u64,
    pub graph_valid_until_unix_ms: u64,
    pub solver_method: PromptSolverMethodV2,
    pub solver_rounds: u32,
    pub solver_evaluations: u32,
    pub incumbent_utility_q32: FixedQ32,
    pub upper_bound_utility_q32: FixedQ32,
    pub optimality_gap_q32: FixedQ32,
    pub total_token_upper_bound: u32,
    pub token_budget: u64,
    pub termination: PromptSolverTerminationV1,
    pub audit_digest: Digest32,
}
