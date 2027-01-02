use std::error::Error;
use std::fmt;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum NduError {
    NativeBoundary(String),
    EmptyContributions,
    ContributionLimitExceeded,
    CandidateLimitExceeded,
    DimensionLimitExceeded,
    PreferenceDimensionLimitExceeded,
    RequiredOrganLimitExceeded,
    EmptyObjectiveDigest,
    EmptyProfileDigest(&'static str),
    EmptyProtocolDigest(&'static str),
    EmptySupportDigest {
        candidate: String,
        organ: String,
    },
    MixedObjective,
    MixedGeneration,
    DuplicateOrganContribution {
        candidate: String,
        organ: String,
    },
    MissingRequiredOrgan {
        candidate: String,
        organ: String,
    },
    MissingAxis {
        candidate: String,
        axis: String,
    },
    UnknownAxis(String),
    DuplicateAxis(String),
    NegativeContributionValue {
        candidate: String,
        organ: String,
        field: &'static str,
        axis: String,
    },
    NegativeCeiling(String),
    MissingAggregationRule(String),
    DuplicateAggregationRule(String),
    AggregationAxisMismatch(String),
    AggregationConflict(String),
    NegativeTolerance(String),
    MissingAbstainCandidate,
    AbstainInfeasible,
    IncompleteScalarization,
    InvalidWeight(String),
    InvalidEta,
    DimensionMismatch,
    PreferenceValueOutOfRange(String),
    StateDigestMismatch,
    IterationExhausted {
        iterations: u32,
        terminal_residual_raw: i64,
    },
    InvalidSolverReceipt(&'static str),
    ProtocolSubjectMismatch,
    SimultaneousHierarchyUpdate(u64),
    ConflictingStagedArtifact {
        generation: u64,
        subject: String,
    },
    InvalidHierarchyRelation {
        generation: u64,
        child: String,
        parent: String,
    },
    Arithmetic,
}

impl NduError {
    #[must_use]
    pub const fn code(&self) -> &'static str {
        match self {
            Self::EmptyContributions
            | Self::ContributionLimitExceeded
            | Self::CandidateLimitExceeded
            | Self::DimensionLimitExceeded
            | Self::PreferenceDimensionLimitExceeded
            | Self::RequiredOrganLimitExceeded => "NDU-E001",
            Self::EmptyObjectiveDigest
            | Self::EmptyProfileDigest(_)
            | Self::EmptyProtocolDigest(_)
            | Self::EmptySupportDigest { .. }
            | Self::MixedObjective
            | Self::MixedGeneration
            | Self::ProtocolSubjectMismatch => "NDU-E002",
            Self::DuplicateOrganContribution { .. } | Self::MissingRequiredOrgan { .. } => {
                "NDU-E003"
            }
            Self::MissingAxis { .. }
            | Self::UnknownAxis(_)
            | Self::DuplicateAxis(_)
            | Self::NegativeContributionValue { .. }
            | Self::NegativeCeiling(_)
            | Self::MissingAggregationRule(_)
            | Self::DuplicateAggregationRule(_)
            | Self::AggregationAxisMismatch(_)
            | Self::AggregationConflict(_)
            | Self::NegativeTolerance(_) => "NDU-E004",
            Self::AbstainInfeasible => "NDU-E005",
            Self::MissingAbstainCandidate => "NDU-E006",
            Self::IncompleteScalarization | Self::InvalidWeight(_) => "NDU-E007",
            Self::InvalidEta
            | Self::DimensionMismatch
            | Self::PreferenceValueOutOfRange(_)
            | Self::StateDigestMismatch
            | Self::IterationExhausted { .. }
            | Self::InvalidSolverReceipt(_) => "NDU-E008",
            Self::SimultaneousHierarchyUpdate(_)
            | Self::ConflictingStagedArtifact { .. }
            | Self::InvalidHierarchyRelation { .. } => "NDU-E009",
            Self::Arithmetic => "NDU-E010",
            Self::NativeBoundary(_) => "NDU-E011",
        }
    }
}

impl fmt::Display for NduError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::EmptyContributions => formatter.write_str("utility contribution set is empty"),
            Self::ContributionLimitExceeded => {
                formatter.write_str("utility contribution set exceeds 4096 records")
            }
            Self::CandidateLimitExceeded => formatter.write_str("candidate limit exceeds 128"),
            Self::DimensionLimitExceeded => formatter.write_str("dimension limit exceeded"),
            Self::PreferenceDimensionLimitExceeded => {
                formatter.write_str("preference dimension must be in the closed interval [1, 64]")
            }
            Self::RequiredOrganLimitExceeded => {
                formatter.write_str("required organ set exceeds 32 entries")
            }
            Self::EmptyObjectiveDigest => formatter.write_str("objective digest must not be zero"),
            Self::EmptyProfileDigest(field) => {
                write!(
                    formatter,
                    "utility profile semantic digest must not be zero: {field}"
                )
            }
            Self::EmptyProtocolDigest(field) => {
                write!(formatter, "protocol digest must not be zero: {field}")
            }
            Self::EmptySupportDigest { candidate, organ } => write!(
                formatter,
                "candidate {candidate} contribution from organ {organ} has an empty support digest"
            ),
            Self::MixedObjective => formatter.write_str("contributions bind different objectives"),
            Self::MixedGeneration => {
                formatter.write_str("contributions bind different generations")
            }
            Self::DuplicateOrganContribution { candidate, organ } => write!(
                formatter,
                "candidate {candidate} has duplicate contribution from organ {organ}"
            ),
            Self::MissingRequiredOrgan { candidate, organ } => write!(
                formatter,
                "candidate {candidate} is missing required organ {organ}"
            ),
            Self::MissingAxis { candidate, axis } => {
                write!(formatter, "candidate {candidate} is missing axis {axis}")
            }
            Self::UnknownAxis(axis) => write!(formatter, "unknown utility axis: {axis}"),
            Self::DuplicateAxis(axis) => write!(formatter, "duplicate utility axis: {axis}"),
            Self::NegativeContributionValue {
                candidate,
                organ,
                field,
                axis,
            } => write!(
                formatter,
                "candidate {candidate} contribution from organ {organ} has negative {field} value for axis {axis}"
            ),
            Self::NegativeCeiling(axis) => {
                write!(formatter, "ceiling must be non-negative: {axis}")
            }
            Self::MissingAggregationRule(axis) => {
                write!(formatter, "missing aggregation rule for axis {axis}")
            }
            Self::DuplicateAggregationRule(axis) => {
                write!(formatter, "duplicate aggregation rule for axis {axis}")
            }
            Self::AggregationAxisMismatch(axis) => {
                write!(
                    formatter,
                    "aggregation policy contains unexpected axis {axis}"
                )
            }
            Self::AggregationConflict(axis) => write!(
                formatter,
                "require-equal aggregation received conflicting values for axis {axis}"
            ),
            Self::NegativeTolerance(axis) => {
                write!(
                    formatter,
                    "Pareto tolerance must be non-negative for axis {axis}"
                )
            }
            Self::MissingAbstainCandidate => {
                formatter.write_str("every legal candidate set must contain abstain")
            }
            Self::AbstainInfeasible => formatter.write_str(
                "explicit abstain must remain feasible after hard, risk and resource filtering",
            ),
            Self::IncompleteScalarization => {
                formatter.write_str("scalarization profile is incomplete")
            }
            Self::InvalidWeight(axis) => write!(formatter, "invalid scalarization weight: {axis}"),
            Self::InvalidEta => {
                formatter.write_str("eta must be in the closed interval [1/16, 1/4]")
            }
            Self::DimensionMismatch => formatter.write_str("preference dimensions do not match"),
            Self::PreferenceValueOutOfRange(axis) => {
                write!(formatter, "preference value must be in [-1,1]: {axis}")
            }
            Self::StateDigestMismatch => formatter.write_str("preference state digest mismatch"),
            Self::IterationExhausted {
                iterations,
                terminal_residual_raw,
            } => write!(
                formatter,
                "preference solver remained unavailable after {iterations} iterations; terminal residual raw={terminal_residual_raw}"
            ),
            Self::InvalidSolverReceipt(field) => {
                write!(formatter, "invalid local solver receipt invariant: {field}")
            }
            Self::ProtocolSubjectMismatch => {
                formatter.write_str("solver receipt subject does not match iteration context")
            }
            Self::SimultaneousHierarchyUpdate(generation) => write!(
                formatter,
                "parent and child hierarchy subjects update in generation {generation}"
            ),
            Self::ConflictingStagedArtifact {
                generation,
                subject,
            } => write!(
                formatter,
                "subject {subject} selects conflicting staged artifacts in generation {generation}"
            ),
            Self::InvalidHierarchyRelation {
                generation,
                child,
                parent,
            } => write!(
                formatter,
                "invalid staged hierarchy relation in generation {generation}: child {child}, parent {parent}"
            ),
            Self::Arithmetic => formatter.write_str("deterministic Q32 arithmetic failed"),
            Self::NativeBoundary(message) => {
                write!(formatter, "HIA NDU boundary rejected the result: {message}")
            }
        }
    }
}

impl Error for NduError {}
