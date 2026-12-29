//! Exact, bounded configuration QP for at most four variables and seven rows.
//! Solves the declared quadratic only. This is not authority, a physical law,
//! a training step, or an assessment of a different Hamiltonian approximation.

use std::error::Error;
use std::fmt;
use std::mem::size_of;

use crate::EpisodeWorkAccountV1;
use crate::EpisodeWorkFailureV1;
use crate::episode_work::EpisodeCounter;

#[path = "compact_qp_arithmetic.rs"]
mod arithmetic;
#[path = "compact_qp_solve.rs"]
mod solve;
#[path = "compact_qp_validate.rs"]
mod validate;

use arithmetic::Engine;

pub const COMPACT_QP_MAX_VARIABLES_V1: usize = 4;
pub const COMPACT_QP_MAX_CONSTRAINTS_V1: usize = 7;
pub const COMPACT_QP_MAX_SUBSETS_V1: usize = 99;
const RETAINED_BYTES: usize = 98_304;
type QpResult<T> = Result<T, CompactQpErrorV1>;
type Rat = CompactQpRationalV1;

/// Input fractions may be unreduced. Denominators must be strictly positive.
/// All inactive array slots must be the exact ZERO input, including denominator.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CompactQpFractionInputV1 {
    pub numerator: i128,
    pub denominator: i128,
}
impl CompactQpFractionInputV1 {
    pub const ZERO: Self = Self::integer(0);

    pub const fn integer(value: i128) -> Self {
        Self {
            numerator: value,
            denominator: 1,
        }
    }
}

/// D^T upper_combinations[i]=e_i and d^T upper_combinations[i]<=upper[i].
/// D^T lower_combinations[i]=-e_i and d^T lower_combinations[i]<=-lower[i].
/// Every combination must be nonnegative. This is checked against the full D.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CompactQpBoxEvidenceV1 {
    pub lower: [CompactQpFractionInputV1; 4],
    pub upper: [CompactQpFractionInputV1; 4],
    pub lower_combinations: [[CompactQpFractionInputV1; 7]; 4],
    pub upper_combinations: [[CompactQpFractionInputV1; 7]; 4],
}

/// F(a)=linear^T a-a^T curvature a/2, subject to normals*a<=bounds.
/// Entirely inline, with no pointers, strings, vectors, or external callbacks.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CompactQpInputV1 {
    pub variables: u8,
    pub constraints: u8,
    pub linear: [CompactQpFractionInputV1; 4],
    pub curvature: [[CompactQpFractionInputV1; 4]; 4],
    pub normals: [[CompactQpFractionInputV1; 4]; 7],
    pub bounds: [CompactQpFractionInputV1; 7],
    pub feasible: [CompactQpFractionInputV1; 4],
    pub box_evidence: Option<CompactQpBoxEvidenceV1>,
}

/// Canonical signed rational, with a positive denominator. Construction is
/// private and checked; getters do not confer an operation or release permit.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CompactQpRationalV1 {
    numerator: i128,
    denominator: i128,
}
impl CompactQpRationalV1 {
    const ZERO: Self = Self {
        numerator: 0,
        denominator: 1,
    };
    const ONE: Self = Self {
        numerator: 1,
        denominator: 1,
    };
    const HALF: Self = Self {
        numerator: 1,
        denominator: 2,
    };

    pub fn numerator(self) -> i128 {
        self.numerator
    }
    pub fn denominator(self) -> i128 {
        self.denominator
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CompactQpErrorV1 {
    Work(EpisodeWorkFailureV1),
    LocalBudget(&'static str),
    ArithmeticOverflow(&'static str),
    DivisionByZero,
    InvalidShape,
    UnsupportedLayout,
    InvalidFraction,
    InvalidPadding,
    NonsymmetricCurvature,
    MissingBoxEvidence,
    InvalidFeasiblePoint,
    InvalidBoxEvidence,
    InternalInvariant,
    AlreadyUsed,
    Unwound,
}
impl fmt::Display for CompactQpErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for CompactQpErrorV1 {}

/// Counts admitted primitive work, including an attempted checked operation
/// that overflows. Bit observations cover integer arithmetic/GCD operands and
/// successful results, not hidden unbounded integers or machine instructions.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct CompactQpMetricsV1 {
    pub charged_work_units: u64,
    pub rational_requests: u64,
    pub rational_returns: u64,
    pub integer_operations: u64,
    pub integer_comparisons: u64,
    pub gcd_steps: u64,
    pub rational_comparisons: u64,
    pub structure_units: u64,
    pub subset_requests: u16,
    pub rank_requests: u16,
    pub kkt_requests: u16,
    pub singular_returns: u16,
    pub unique_returns: u16,
    pub maximum_observed_magnitude_bits: u16,
    pub maximum_preflight_magnitude_bits: u16,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CompactQpStageV1 {
    NotStarted,
    Input,
    Domain,
    Rank,
    Kkt,
    Candidate,
    Objective,
    FinalCheckpoint,
    Complete,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CompactQpSubsetDispositionV1 {
    DependentNormals,
    SingularKkt,
    InfeasiblePoint,
    NegativeMultiplier,
    Accepted,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CompactQpSubsetRecordV1 {
    mask: u8,
    dimension: u8,
    disposition: CompactQpSubsetDispositionV1,
    point: Option<[Rat; 4]>,
    multipliers: Option<[Rat; 7]>,
    value: Option<Rat>,
}
impl CompactQpSubsetRecordV1 {
    pub fn mask(&self) -> u8 {
        self.mask
    }
    pub fn kkt_dimension(&self) -> u8 {
        self.dimension
    }
    pub fn disposition(&self) -> CompactQpSubsetDispositionV1 {
        self.disposition
    }
    pub fn point(&self) -> Option<[Rat; 4]> {
        self.point
    }
    pub fn multipliers(&self) -> Option<[Rat; 7]> {
        self.multipliers
    }
    pub fn value(&self) -> Option<Rat> {
        self.value
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CompactQpIncumbentV1 {
    point: [Rat; 4],
    value: Rat,
    subset_mask: Option<u8>,
}
impl CompactQpIncumbentV1 {
    pub fn point(&self) -> [Rat; 4] {
        self.point
    }
    pub fn value(&self) -> Rat {
        self.value
    }
    /// None means the validated initial feasible point won the deterministic tie.
    pub fn subset_mask(&self) -> Option<u8> {
        self.subset_mask
    }
}

/// A read-only retained prefix. A lower value appears only after the full domain
/// evidence and its objective have passed. An upper appears only after its full
/// construction. Complete is set only after every subset and the final account
/// checkpoint; a singular subset is never a budget or arithmetic failure.
#[derive(Debug)]
pub struct CompactQpProgressV1 {
    started: bool,
    in_flight: bool,
    complete: bool,
    first_error: Option<CompactQpErrorV1>,
    stage: CompactQpStageV1,
    current_subset: Option<u8>,
    metrics: CompactQpMetricsV1,
    input: Option<CompactQpInputV1>,
    compact_domain_verified: bool,
    coarse_upper: Option<Rat>,
    incumbent: Option<CompactQpIncumbentV1>,
    records: [Option<CompactQpSubsetRecordV1>; COMPACT_QP_MAX_SUBSETS_V1],
    record_count: usize,
}
impl CompactQpProgressV1 {
    pub fn started(&self) -> bool {
        self.started
    }
    pub fn in_flight(&self) -> bool {
        self.in_flight
    }
    pub fn complete(&self) -> bool {
        self.complete
    }
    pub fn first_error(&self) -> Option<CompactQpErrorV1> {
        self.first_error
    }
    pub fn stage(&self) -> CompactQpStageV1 {
        self.stage
    }
    pub fn current_subset(&self) -> Option<u8> {
        self.current_subset
    }
    pub fn metrics(&self) -> CompactQpMetricsV1 {
        self.metrics
    }
    pub fn input(&self) -> Option<&CompactQpInputV1> {
        self.input.as_ref()
    }
    pub fn compact_domain_verified(&self) -> bool {
        self.compact_domain_verified
    }
    pub fn incumbent(&self) -> Option<&CompactQpIncumbentV1> {
        self.incumbent.as_ref()
    }
    pub fn coarse_upper(&self) -> Option<Rat> {
        self.coarse_upper
    }
    pub fn upper(&self) -> Option<Rat> {
        if self.complete {
            self.incumbent.as_ref().map(|best| best.value)
        } else {
            self.coarse_upper
        }
    }
    pub fn subsets(&self) -> impl Iterator<Item = &CompactQpSubsetRecordV1> {
        self.records[..self.record_count]
            .iter()
            .filter_map(Option::as_ref)
    }
}

/// One solve, one private counter, one existing episode. No replacement control,
/// reconstructed work report, cloned attempt, or numerical fallback is accepted.
#[derive(Debug)]
pub struct EpisodeCompactQpV1 {
    counter: EpisodeCounter,
    progress: CompactQpProgressV1,
}
impl EpisodeCompactQpV1 {
    pub fn new(account: &EpisodeWorkAccountV1) -> QpResult<Self> {
        let mut counter = account.counter().map_err(CompactQpErrorV1::Work)?;
        // These representation bounds make the source-level structural budget
        // explicit. A different layout is rejected before any retained copy.
        if size_of::<Rat>() != 32
            || size_of::<usize>() > 8
            || size_of::<CompactQpInputV1>() > 8_192
            || size_of::<validate::Problem>() > 4_096
            || size_of::<CompactQpSubsetRecordV1>() > 512
            || size_of::<CompactQpIncumbentV1>() > 192
        {
            counter.reject(EpisodeWorkFailureV1::Consumer("compact_qp_layout"));
            return Err(CompactQpErrorV1::UnsupportedLayout);
        }
        if size_of::<Self>() > RETAINED_BYTES {
            counter.reject(EpisodeWorkFailureV1::Consumer("compact_qp_retention"));
            return Err(CompactQpErrorV1::LocalBudget("retained_bytes"));
        }
        let bytes = u64::try_from(size_of::<Self>()).map_err(|_| {
            counter.reject(EpisodeWorkFailureV1::Arithmetic);
            CompactQpErrorV1::ArithmeticOverflow("retained_size")
        })?;
        counter.charge(bytes).map_err(CompactQpErrorV1::Work)?;
        let metrics = CompactQpMetricsV1 {
            charged_work_units: counter.spent(),
            structure_units: bytes,
            ..CompactQpMetricsV1::default()
        };
        Ok(Self {
            counter,
            progress: CompactQpProgressV1 {
                started: false,
                in_flight: false,
                complete: false,
                first_error: None,
                stage: CompactQpStageV1::NotStarted,
                current_subset: None,
                metrics,
                input: None,
                compact_domain_verified: false,
                coarse_upper: None,
                incumbent: None,
                records: [None; COMPACT_QP_MAX_SUBSETS_V1],
                record_count: 0,
            },
        })
    }

    /// Repeated calls do no work and cannot restart a failed or completed solve.
    /// All newly entered failures are retained and fence the same episode.
    pub fn solve(&mut self, input: &CompactQpInputV1) -> QpResult<&CompactQpProgressV1> {
        if self.progress.started {
            return Err(self
                .progress
                .first_error
                .unwrap_or(CompactQpErrorV1::AlreadyUsed));
        }
        let result = {
            let mut engine = Engine::new(self);
            let result = engine.solve_input(input);
            engine.finish(result)
        };
        result?;
        Ok(&self.progress)
    }

    pub fn progress(&self) -> &CompactQpProgressV1 {
        &self.progress
    }
}

#[cfg(test)]
#[path = "compact_qp_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "compact_qp_boundary_tests.rs"]
mod boundary_tests;
