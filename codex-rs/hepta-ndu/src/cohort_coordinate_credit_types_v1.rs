//! Inspection data for fixed-unit, fixed-public-partition smooth coordinates.
//! Q32 cotangents differentiate real net/gross/cost or real log(E), not raw ticks.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use crate::RiccatiIntervalV1;
use crate::riccati_common_clock::CohortTransportArithmeticV2;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct CohortCotangentQ32V1 {
    pub(super) lower_raw: i64,
    pub(super) upper_raw: i64,
}
impl CohortCotangentQ32V1 {
    pub fn lower_raw(&self) -> i64 {
        self.lower_raw
    }
    pub fn upper_raw(&self) -> i64 {
        self.upper_raw
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CohortCoordinateScopeV1 {
    FixedUnitRowsFixedPublicPartitionSmoothRiccati,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CohortCreditStageV1 {
    Waiting { age: u8 },
    Post { program: usize },
}

/// Identities describe the existing private primal; no external binding constructor.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CohortCreditBindingV1 {
    pub(super) source: Digest32,
    pub(super) assessment: Digest32,
    pub(super) policy: Digest32,
    pub(super) units: Digest32,
    pub(super) original_value: RiccatiIntervalV1,
}
impl CohortCreditBindingV1 {
    pub fn source(&self) -> Digest32 {
        self.source
    }
    pub fn assessment(&self) -> Digest32 {
        self.assessment
    }
    pub fn policy(&self) -> Digest32 {
        self.policy
    }
    pub fn units(&self) -> Digest32 {
        self.units
    }
    pub fn original_value(&self) -> RiccatiIntervalV1 {
        self.original_value
    }
}

/// Pushed before the first fallible numerical derivative; returned pieces stay put.
#[derive(Debug)]
pub struct CohortLocalCreditAttemptV1 {
    pub(super) stage: CohortCreditStageV1,
    pub(super) arithmetic: CohortTransportArithmeticV2,
    pub(super) incoming: CohortCotangentQ32V1,
    pub(super) derivatives: Option<(CohortCotangentQ32V1, CohortCotangentQ32V1)>,
    pub(super) mean: Option<CohortCotangentQ32V1>,
    pub(super) log_e: Option<CohortCotangentQ32V1>,
    pub(super) complete: bool,
}
impl CohortLocalCreditAttemptV1 {
    pub fn stage(&self) -> CohortCreditStageV1 {
        self.stage
    }
    pub fn arithmetic(&self) -> CohortTransportArithmeticV2 {
        self.arithmetic
    }
    pub fn incoming(&self) -> CohortCotangentQ32V1 {
        self.incoming
    }
    pub fn derivatives(&self) -> Option<(CohortCotangentQ32V1, CohortCotangentQ32V1)> {
        self.derivatives
    }
    pub fn mean_credit(&self) -> Option<CohortCotangentQ32V1> {
        self.mean
    }
    pub fn log_e_credit(&self) -> Option<CohortCotangentQ32V1> {
        self.log_e
    }
    pub fn complete(&self) -> bool {
        self.complete
    }
}

#[derive(Debug)]
pub struct CohortEdgeCreditAttemptV1 {
    pub(super) age: u8,
    pub(super) edge: usize,
    pub(super) target: CohortCreditStageV1,
    pub(super) count: u32,
    pub(super) total: u32,
    pub(super) clock: u8,
    pub(super) cost: FixedQ32,
    pub(super) value: RiccatiIntervalV1,
    pub(super) mean_credit: CohortCotangentQ32V1,
    pub(super) before: CohortCotangentQ32V1,
    pub(super) contribution: Option<CohortCotangentQ32V1>,
    pub(super) after: Option<CohortCotangentQ32V1>,
    pub(super) complete: bool,
}
impl CohortEdgeCreditAttemptV1 {
    pub fn age_and_ordinal(&self) -> (u8, usize) {
        (self.age, self.edge)
    }
    pub fn target(&self) -> CohortCreditStageV1 {
        self.target
    }
    pub fn exact_count_ratio(&self) -> (u32, u32) {
        (self.count, self.total)
    }
    pub fn public_boundary(&self) -> (u8, FixedQ32) {
        (self.clock, self.cost)
    }
    pub fn original_value(&self) -> RiccatiIntervalV1 {
        self.value
    }
    pub fn mean_credit(&self) -> CohortCotangentQ32V1 {
        self.mean_credit
    }
    pub fn before(&self) -> CohortCotangentQ32V1 {
        self.before
    }
    pub fn contribution(&self) -> Option<CohortCotangentQ32V1> {
        self.contribution
    }
    pub fn after(&self) -> Option<CohortCotangentQ32V1> {
        self.after
    }
    pub fn complete(&self) -> bool {
        self.complete
    }
}

/// Original source row order; negative cumulative-cost credit is used once.
/// Row cumulative-cost and aggregated C0/Done-fee credits are alternative chain
/// rule views, not independent terms to add a second time.
#[derive(Debug)]
pub struct CohortTerminalCreditAttemptV1 {
    pub(super) row: usize,
    pub(super) program: usize,
    pub(super) evidence: Digest32,
    pub(super) gross: FixedQ32,
    pub(super) cost: FixedQ32,
    pub(super) net: RiccatiIntervalV1,
    pub(super) count: u32,
    pub(super) mean_credit: CohortCotangentQ32V1,
    pub(super) gross_credit: Option<CohortCotangentQ32V1>,
    pub(super) cost_credit: Option<CohortCotangentQ32V1>,
    pub(super) fee_sum_after: Option<CohortCotangentQ32V1>,
    pub(super) initial_sum_after: Option<CohortCotangentQ32V1>,
    pub(super) complete: bool,
}
impl CohortTerminalCreditAttemptV1 {
    pub fn row_and_program(&self) -> (usize, usize) {
        (self.row, self.program)
    }
    pub fn evidence(&self) -> Digest32 {
        self.evidence
    }
    pub fn original_terminal(&self) -> (FixedQ32, FixedQ32, RiccatiIntervalV1) {
        (self.gross, self.cost, self.net)
    }
    pub fn exact_unit_ratio(&self) -> (u32, u32) {
        (1, self.count)
    }
    pub fn mean_credit(&self) -> CohortCotangentQ32V1 {
        self.mean_credit
    }
    pub fn net_credit(&self) -> Option<CohortCotangentQ32V1> {
        self.gross_credit
    }
    pub fn gross_credit(&self) -> Option<CohortCotangentQ32V1> {
        self.gross_credit
    }
    pub fn cumulative_cost_credit(&self) -> Option<CohortCotangentQ32V1> {
        self.cost_credit
    }
    pub fn fee_sum_after(&self) -> Option<CohortCotangentQ32V1> {
        self.fee_sum_after
    }
    pub fn initial_cost_sum_after(&self) -> Option<CohortCotangentQ32V1> {
        self.initial_sum_after
    }
    pub fn complete(&self) -> bool {
        self.complete
    }
}

/// Program ordinal resolves to the unchanged complete public Done key in the primal.
#[derive(Debug)]
pub struct CohortDoneFeeCreditV1 {
    pub(super) program: usize,
    pub(super) fee: FixedQ32,
    pub(super) count: u32,
    pub(super) accumulated: u32,
    pub(super) credit: CohortCotangentQ32V1,
}
impl CohortDoneFeeCreditV1 {
    pub fn program(&self) -> usize {
        self.program
    }
    pub fn paid_fee(&self) -> FixedQ32 {
        self.fee
    }
    pub fn expected_and_accumulated(&self) -> (u32, u32) {
        (self.count, self.accumulated)
    }
    pub fn credit(&self) -> CohortCotangentQ32V1 {
        self.credit
    }
}

/// No constructor, Clone, owner conversion, or gradient-adoption authority.
#[derive(Debug)]
pub struct CohortCoordinateCreditReceiptV1 {
    pub(super) binding: CohortCreditBindingV1,
    pub(super) initial_cost: FixedQ32,
    pub(super) initial_credit: CohortCotangentQ32V1,
    pub(super) terminal_rows: u32,
    pub(super) done_groups: u32,
    pub(super) waiting_rows: u32,
    pub(super) edge_rows: u32,
    pub(super) charged_units: u64,
}
impl CohortCoordinateCreditReceiptV1 {
    pub fn binding(&self) -> CohortCreditBindingV1 {
        self.binding
    }
    pub fn initial_cost_credit(&self) -> (FixedQ32, CohortCotangentQ32V1) {
        (self.initial_cost, self.initial_credit)
    }
    pub fn row_counts(&self) -> (u32, u32, u32, u32) {
        (
            self.terminal_rows,
            self.done_groups,
            self.waiting_rows,
            self.edge_rows,
        )
    }
    pub fn charged_units(&self) -> u64 {
        self.charged_units
    }
    pub fn scope(&self) -> CohortCoordinateScopeV1 {
        CohortCoordinateScopeV1::FixedUnitRowsFixedPublicPartitionSmoothRiccati
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
    pub fn synthetic(&self) -> bool {
        true
    }
}
