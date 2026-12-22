//! Fixed-original-anchor numerics for one bounded g1 -> g2 -> g3 readout step.
//!
//! The g1 contract and moments define the objective. The actual g2 head supplies
//! deployment identity and every non-action parameter. This module neither
//! authenticates sources nor publishes, installs, or adopts its g3 candidate.

use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CellHeadError;
use crate::CellHeadV1;
use crate::HeadLearningErrorV1;
use crate::HeadRidgeErrorV1;
use crate::HeadRidgeFitV1;
use crate::HeadStatisticsV1;
use crate::canonical_cell_head_digest_v1;
use crate::fit_cell_head_ridge_v1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum FixedAnchorReadoutErrorV1 {
    GenerationMismatch,
    DeployedHeadMismatch,
    Statistics(HeadLearningErrorV1),
    Fit(HeadRidgeErrorV1),
    Head(CellHeadError),
}

impl fmt::Display for FixedAnchorReadoutErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for FixedAnchorReadoutErrorV1 {}

/// A numerical candidate, not a source grant or installed-model receipt.
/// Private fields bind the result to the exact moments actually passed to fit.
#[derive(Clone, Debug)]
pub struct FixedAnchorReadoutFitV1 {
    head: CellHeadV1,
    training_fit: HeadRidgeFitV1,
    anchor_head_digest: Digest32,
    deployed_head_digest: Digest32,
    numeric_snapshot_digest: Digest32,
    numeric_snapshot_bytes: u64,
    regularization_q24: u64,
    has_action_change: bool,
}

impl FixedAnchorReadoutFitV1 {
    /// The g3 candidate with fitted action rows and unchanged g2 auxiliary rows.
    pub fn head(&self) -> &CellHeadV1 {
        &self.head
    }

    /// Original g1-space solver diagnostics. Its head is not the g3 candidate.
    pub fn training_fit(&self) -> &HeadRidgeFitV1 {
        &self.training_fit
    }

    pub fn anchor_head_digest(&self) -> Digest32 {
        self.anchor_head_digest
    }

    pub fn deployed_head_digest(&self) -> Digest32 {
        self.deployed_head_digest
    }

    /// Exact contract, sample identities and moments consumed by this solve.
    pub fn numeric_snapshot_digest(&self) -> Digest32 {
        self.numeric_snapshot_digest
    }

    /// Canonical snapshot length, not raw trace bytes or measured working RSS.
    pub fn numeric_snapshot_bytes(&self) -> u64 {
        self.numeric_snapshot_bytes
    }

    pub fn regularization_q24(&self) -> u64 {
        self.regularization_q24
    }

    /// Compares only action coefficients and bias against the supplied g2 head.
    /// A false result does not authorize discarding newly retained source rows.
    pub fn has_action_change(&self) -> bool {
        self.has_action_change
    }
}

/// Fit the original-anchor objective using cumulative, already compiled moments.
///
/// This preserves the existing solver's g1 contract, prior, objective and bounded
/// arithmetic checks. It does not relabel g2 as g1 or use g2 as a moving prior.
/// The caller must establish ordered actions, feature/normalization semantics,
/// actual deployment and both current source closures; equal head dimensions do
/// not establish those facts. Runtime publication/adoption is a separate owner
/// operation. Floating-point fitting is not a consensus primitive.
///
/// The function is synchronous and bounded by the existing moment/solver limits;
/// it does not preempt a running fit or claim an OS memory/time reservation.
pub fn fit_fixed_anchor_readout_successor_v1(
    statistics: &HeadStatisticsV1,
    anchor: &CellHeadV1,
    deployed: &CellHeadV1,
    regularization_q24: u64,
) -> Result<FixedAnchorReadoutFitV1, FixedAnchorReadoutErrorV1> {
    if anchor.generation().get() != 1 || deployed.generation().get() != 2 {
        return Err(FixedAnchorReadoutErrorV1::GenerationMismatch);
    }
    if anchor.cell_id() != deployed.cell_id()
        || anchor.encoder_digest() != deployed.encoder_digest()
        || anchor.input_width() != deployed.input_width()
        || anchor.action_width() != deployed.action_width()
    {
        return Err(FixedAnchorReadoutErrorV1::DeployedHeadMismatch);
    }

    let (numeric_snapshot_digest, numeric_snapshot_bytes) = statistics
        .snapshot_binding()
        .map_err(FixedAnchorReadoutErrorV1::Statistics)?;
    let training_fit = fit_cell_head_ridge_v1(statistics, anchor, regularization_q24)
        .map_err(FixedAnchorReadoutErrorV1::Fit)?;

    let action_width = deployed.action_width();
    let action_weights = deployed.input_width() * action_width;
    let fitted = &training_fit.head;
    let has_action_change = fitted.weights_q24()[..action_weights]
        != deployed.weights_q24()[..action_weights]
        || fitted.bias_q24()[..action_width] != deployed.bias_q24()[..action_width];
    let mut weights = deployed.weights_q24().to_vec();
    let mut bias = deployed.bias_q24().to_vec();
    weights[..action_weights].copy_from_slice(&fitted.weights_q24()[..action_weights]);
    bias[..action_width].copy_from_slice(&fitted.bias_q24()[..action_width]);

    let generation = Generation::new(/*value*/ 3)
        .map_err(|_| FixedAnchorReadoutErrorV1::GenerationMismatch)?;
    let digest = canonical_cell_head_digest_v1(
        deployed.cell_id(),
        generation,
        deployed.encoder_digest(),
        deployed.input_width(),
        action_width,
        &weights,
        &bias,
        deployed.abstain_threshold_q24(),
    );
    let head = CellHeadV1::new(
        deployed.cell_id().clone(),
        generation,
        deployed.encoder_digest(),
        digest,
        deployed.input_width(),
        action_width,
        weights,
        bias,
        deployed.abstain_threshold_q24(),
    )
    .map_err(FixedAnchorReadoutErrorV1::Head)?;

    Ok(FixedAnchorReadoutFitV1 {
        head,
        training_fit,
        anchor_head_digest: anchor.head_digest(),
        deployed_head_digest: deployed.head_digest(),
        numeric_snapshot_digest,
        numeric_snapshot_bytes,
        regularization_q24,
        has_action_change,
    })
}

#[cfg(test)]
#[path = "fixed_anchor_readout_tests.rs"]
mod tests;
