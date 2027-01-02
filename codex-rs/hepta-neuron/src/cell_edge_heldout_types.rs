//! Bounded numerical comparisons, without source, adoption or payment authority.

use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellEdgeBindingV1;
use crate::CellEdgeCostV1;
use crate::CellHeadOutputV1;

pub const CELL_EDGE_HELDOUT_PROFILE_V1: &str = "cell-edge-three-path-heldout-action-value-q24-v1";

/// Cold bytes and declared ordered action semantics, not authenticated provenance.
#[derive(Clone, Copy, Debug)]
pub struct CellEdgeHeldoutArtifactV1<'a> {
    pub bytes: &'a [u8],
    pub action_semantics_digest: Digest32,
}

#[derive(Clone, Copy, Debug)]
pub struct CellEdgeHeldoutCandidatesV1<'a> {
    pub no_change: CellEdgeHeldoutArtifactV1<'a>,
    pub direct: CellEdgeHeldoutArtifactV1<'a>,
    pub relu: CellEdgeHeldoutArtifactV1<'a>,
    pub upstream_bytes: &'a [u8],
}

#[derive(Clone, Copy, Debug)]
pub struct CellEdgeHeldoutPlanV1 {
    pub evaluation_scope_digest: Digest32,
    pub action_semantics_digest: Digest32,
}

/// IDs, source identity and labels remain caller declarations.
#[derive(Clone, Debug)]
pub struct CellEdgeHeldoutRowV1 {
    pub row_id: Digest32,
    pub source_digest: Digest32,
    pub input_q24: Vec<i64>,
    /// Every ordered action logit, followed by value; no uncertainty label.
    pub targets_q24: Vec<i64>,
}

/// The caller must supply the complete union of every candidate's training and
/// optimization-retention rows. This type does not prove that union is complete.
#[derive(Clone, Copy, Debug)]
pub struct CellEdgeHeldoutExcludedRowV1 {
    pub row_id: Digest32,
    pub input_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellEdgeHeldoutPathV1 {
    NoChange,
    Direct,
    Relu,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellEdgeHeldoutErrorV1 {
    Plan,
    Artifact,
    Binding,
    Rows,
    SplitOverlap,
    Factory,
    Encoder,
    Head,
    Incomplete,
    NotRun,
}

impl fmt::Display for CellEdgeHeldoutErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for CellEdgeHeldoutErrorV1 {}

#[derive(Clone, Debug)]
pub struct CellEdgeHeldoutObservationV1 {
    pub row_id: Digest32,
    pub input_digest: Digest32,
    /// The actual owner request, including failed calls. None means not invoked.
    pub request_id: Option<StableId>,
    pub feature_digest: Option<Digest32>,
    pub base_feature_digest: Option<Digest32>,
    /// Successful abstentions retain their full output but yield no full metrics.
    pub output: Result<CellHeadOutputV1, CellEdgeHeldoutErrorV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellEdgeHeldoutMetricsV1 {
    pub rows: usize,
    pub action_matches: usize,
    pub action_squared_error_q48: u128,
    pub value_squared_error_q48: u128,
}

/// All three attempts and every row survive any path failure. Timings are nested
/// wall intervals, not additive CPU time; product counts bound full head shapes.
#[derive(Clone, Debug)]
pub struct CellEdgeHeldoutAttemptV1 {
    pub path: CellEdgeHeldoutPathV1,
    pub artifact_digest: Digest32,
    pub head_digest: Digest32,
    pub encoder_digest: Digest32,
    pub edge_binding: Option<CellEdgeBindingV1>,
    pub setup_error: Option<CellEdgeHeldoutErrorV1>,
    pub observations: Vec<CellEdgeHeldoutObservationV1>,
    pub base_owner_attempts: u64,
    pub downstream_head_attempts: u64,
    pub downstream_affine_products_bound: u64,
    pub encoder_cost: Option<CellEdgeCostV1>,
    pub complete_metrics: Option<CellEdgeHeldoutMetricsV1>,
    pub elapsed_nanos: u128,
}

/// Constructed only by the runner; still a descriptive, non-authorizing result.
/// No selection, signing, adoption, grant or reward capability is carried here.
#[derive(Clone, Debug)]
pub struct CellEdgeHeldoutRunV1 {
    pub(crate) input_binding_digest: Digest32,
    pub(crate) attempts: [CellEdgeHeldoutAttemptV1; 3],
    pub(crate) comparison_error: Option<CellEdgeHeldoutErrorV1>,
    pub(crate) elapsed_nanos: u128,
}

impl CellEdgeHeldoutRunV1 {
    pub fn input_binding_digest(&self) -> Digest32 {
        self.input_binding_digest
    }

    pub fn attempts(&self) -> &[CellEdgeHeldoutAttemptV1; 3] {
        &self.attempts
    }

    pub fn comparison_error(&self) -> Option<CellEdgeHeldoutErrorV1> {
        self.comparison_error
    }

    pub fn elapsed_nanos(&self) -> u128 {
        self.elapsed_nanos
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}
