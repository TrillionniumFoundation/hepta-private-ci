//! Declared structures, complete attempt records and numerical failure outcomes.
//! These descriptive types do not authenticate sources or authorize adoption.

use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::CellEdgeBindingV1;
use crate::CellEdgeCostV1;
use crate::CellEdgeError;
use crate::CellEdgeObjectiveError;
use crate::CellEdgeObjectiveV1;
use crate::CellEdgeScoreV1;
use crate::CellHeadArtifactV1;
use crate::CellHeadError;
use crate::CellHeadFitReceiptV1;
use crate::CellHeadRidgeError;
use crate::CellHeadRidgePlanV1;
use crate::SharedEncoderError;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellEdgeTopologyV1 {
    Direct,
    Relu,
}

/// Row/source IDs are assertions; actual input vectors are encoded by the owner.
#[derive(Clone, Debug)]
pub struct CellEdgeTrainingRowV1 {
    pub row_id: Digest32,
    pub source_digest: Digest32,
    pub input_q24: Vec<i64>,
    pub targets_q24: Vec<i64>,
}

#[derive(Clone, Debug)]
pub struct CellEdgeSelectionPlanV1 {
    pub fit: CellHeadRidgePlanV1,
    /// Its exact Q24 lambda must equal fit.ridge, including bias regularization.
    pub objective: CellEdgeObjectiveV1,
}

#[derive(Clone, Debug)]
pub struct CellEdgeFitOutcomeV1 {
    pub artifact: CellHeadArtifactV1,
    pub fit_receipt: CellHeadFitReceiptV1,
    pub score: CellEdgeScoreV1,
}

/// Every fixed candidate is attempted once; failures and unselected successes
/// retain their costs. Wall intervals are nested, not additive with total time.
#[derive(Clone, Debug)]
pub struct CellEdgeAttemptV1 {
    pub topology: CellEdgeTopologyV1,
    pub binding: Option<CellEdgeBindingV1>,
    pub expanded_parent_head_digest: Option<Digest32>,
    pub trainable_scalars: usize,
    pub downstream_scalars: usize,
    pub upstream_scalars: usize,
    pub fit_attempts: u64,
    pub downstream_evaluation_attempts: u64,
    /// Full-shape product bound, including any partially refused head evaluation.
    pub downstream_affine_products_bound: u64,
    pub fit_elapsed_nanos: u128,
    pub encoder_cost: Option<CellEdgeCostV1>,
    /// Includes failed factory/construction, copying, encoding, fit and evaluation.
    pub elapsed_nanos: u128,
    pub outcome: Result<CellEdgeFitOutcomeV1, CellEdgeSelectionError>,
}

#[derive(Clone, Debug)]
pub struct CellEdgeSelectionRunV1 {
    pub original_parent_head_digest: Digest32,
    pub plan: CellEdgeSelectionPlanV1,
    pub training_rows: usize,
    pub attempts: [CellEdgeAttemptV1; 2],
    /// Both candidates must complete; exact objective ties select Direct.
    pub selected: Option<CellEdgeTopologyV1>,
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellEdgeSelectionError {
    Plan,
    Rows,
    Binding,
    Artifact,
    Abstain,
    Source(CellEdgeError),
    Encoder(SharedEncoderError),
    Head(CellHeadError),
    Fit(CellHeadRidgeError),
    Objective(CellEdgeObjectiveError),
}

impl fmt::Display for CellEdgeSelectionError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for CellEdgeSelectionError {}
