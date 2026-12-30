//! Actual immutable-batch verification for the provided coordinate rows.

use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;

use super::CellHeadCoordinateErrorV1;
use super::CellHeadCoordinateProposalV1;
use super::digest_rows;

/// Actual single-trunc0 losses on the frozen, supplied numerical observations.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadCoordinateLossV1 {
    pub proposal_digest: Digest32,
    pub rows_digest: Digest32,
    pub evaluation_digest: Digest32,
    pub sample_count: usize,
    pub base_loss_q48: u128,
    pub candidate_loss_q48: u128,
}

impl CellHeadCoordinateLossV1 {
    pub fn strictly_improves_provided_rows(&self) -> bool {
        self.candidate_loss_q48 < self.base_loss_q48
    }
}

/// Verify the original ordered rows against actual, independently obtained
/// generation-bound batches. This never creates or relabels an encoder batch.
/// Both batches must contain exactly the original numerical features; matching
/// encoder identities alone cannot establish that equality. A nondecreasing
/// actual loss is returned explicitly, with no adoption or quality assertion.
pub fn evaluate_cell_head_coordinate_rows_v1(
    proposal: &CellHeadCoordinateProposalV1,
    rows: &[HeadTrainingRowV1],
    batches: &[(&SharedFeatureBatchV1, &SharedFeatureBatchV1)],
) -> Result<CellHeadCoordinateLossV1, CellHeadCoordinateErrorV1> {
    use CellHeadCoordinateErrorV1 as E;
    let candidate = proposal.candidate_head().ok_or(E::NoCandidate)?;
    if rows.len() != proposal.sample_count
        || digest_rows(proposal.contract_digest, rows) != proposal.rows_digest
    {
        return Err(E::RowsChanged);
    }
    if batches.len() != rows.len() {
        return Err(E::BatchMismatch);
    }
    let mut losses = [0_u128; 2];
    let mut digest = Digest32Builder::default();
    digest.update(b"hepta.cell-head.coordinate-actual-loss.v1");
    digest.update(proposal.proposal_digest.as_array());
    for (row, (base_batch, candidate_batch)) in rows.iter().zip(batches) {
        for (index, (head, batch)) in [
            (proposal.base_head(), base_batch),
            (candidate, candidate_batch),
        ]
        .into_iter()
        .enumerate()
        {
            if batch.feature_vector_q24() != row.features_q24 {
                return Err(E::BatchMismatch);
            }
            let output = head.evaluate(batch).map_err(E::Evaluate)?;
            let error = i128::from(output.action_logits_q24[proposal.action])
                - i128::from(row.targets_q24[proposal.action]);
            let square = u128::try_from(error.checked_mul(error).ok_or(E::ArithmeticOverflow)?)
                .map_err(|_| E::ArithmeticOverflow)?;
            losses[index] = losses[index]
                .checked_add(square)
                .ok_or(E::ArithmeticOverflow)?;
            digest.update(output.action_digest.as_array());
        }
    }
    for loss in losses {
        digest.update(&loss.to_be_bytes());
    }
    Ok(CellHeadCoordinateLossV1 {
        proposal_digest: proposal.proposal_digest,
        rows_digest: proposal.rows_digest,
        evaluation_digest: digest.finish(),
        sample_count: rows.len(),
        base_loss_q48: losses[0],
        candidate_loss_q48: losses[1],
    })
}
