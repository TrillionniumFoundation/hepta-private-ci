//! Dataset-independent constant-zero nuisance for point IPS/SNIPS only.
//! This never fits a reward model or establishes policy TRAIN/DEV/future
//! independence. Complete original policy sources and current owner validation
//! remain required. Qualification continues through the original formal gates.

use crate::DoublyRobustPolicySourceV1;
use crate::DoublyRobustStructuralZeroV1;
use crate::EvaluationPolicySideV1;
use crate::OpeError;
use crate::OpePlan;
use crate::OpeRow;
use crate::TemporalFoldError;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum IpsEstimatorSchemaV1 {
    IpsOnlyDatasetIndependentConstantZeroV1,
}

/// The frozen source validator is shared with Route B; its fitted model is not.
/// The distinct outer seal prevents using either route's receipt as the other.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct IpsOnlyDatasetIndependentV1 {
    source: DoublyRobustStructuralZeroV1,
    digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DatasetIndependentIpsErrorV1 {
    Source(TemporalFoldError),
    Estimate(OpeError),
}
impl std::fmt::Display for DatasetIndependentIpsErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for DatasetIndependentIpsErrorV1 {}

/// Private fields can only be produced by the actual supported point estimator.
/// No confidence, calibration, policy isolation or adoption is certified here.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DatasetIndependentIpsReceiptV1 {
    point: crate::OpeEstimate,
    schema: IpsEstimatorSchemaV1,
    source_digest: Digest32,
    nuisance_digest: Digest32,
    evidence_digest: Digest32,
}
impl DatasetIndependentIpsReceiptV1 {
    pub fn schema(&self) -> IpsEstimatorSchemaV1 {
        self.schema
    }
    pub fn ips(&self) -> FixedQ32 {
        self.point.ips
    }
    pub fn snips(&self) -> FixedQ32 {
        self.point.snips
    }
    pub fn effective_sample_size(&self) -> FixedQ32 {
        self.point.effective_sample_size
    }
    pub fn maximum_observed_weight(&self) -> FixedQ32 {
        self.point.maximum_observed_weight
    }
    pub fn rows(&self) -> usize {
        self.point.rows
    }
    pub fn source_digest(&self) -> Digest32 {
        self.source_digest
    }
    pub fn nuisance_digest(&self) -> Digest32 {
        self.nuisance_digest
    }
    pub fn evidence_digest(&self) -> Digest32 {
        self.evidence_digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl IpsOnlyDatasetIndependentV1 {
    pub fn freeze(
        sources: &[DoublyRobustPolicySourceV1],
    ) -> Result<Self, DatasetIndependentIpsErrorV1> {
        // Only reuse complete-action and support validation, never Route B fit.
        let source = DoublyRobustStructuralZeroV1::freeze(sources)
            .map_err(DatasetIndependentIpsErrorV1::Source)?;
        let digest = Digest32::of_parts(&[
            b"hepta.ope.IpsOnlyDatasetIndependentV1.source.v1",
            source.source_digest().as_array(),
        ]);
        Ok(Self { source, digest })
    }
    pub fn source_digest(&self) -> Digest32 {
        self.digest
    }
    pub fn nuisance_digest() -> Digest32 {
        Digest32::of_bytes(b"hepta.ope.IpsOnlyDatasetIndependentV1.nuisance.v1; all actions exactly zero; no dataset or fit")
    }
    /// `current_sources` must be materialized afresh by the original owner.
    /// This numerical API cannot turn a supplied clone into current provenance.
    pub fn evaluate(
        &self,
        side: EvaluationPolicySideV1,
        plan: &OpePlan,
        observations: &[OpeRow],
        current_sources: &[DoublyRobustPolicySourceV1],
    ) -> Result<DatasetIndependentIpsReceiptV1, DatasetIndependentIpsErrorV1> {
        if Self::freeze(current_sources)? != *self {
            return Err(DatasetIndependentIpsErrorV1::Source(
                TemporalFoldError::StructuralZeroSource,
            ));
        }
        self.source
            .bind_observations(side, observations)
            .map_err(DatasetIndependentIpsErrorV1::Source)?;
        let nuisance_digest = Self::nuisance_digest();
        let mut rows = observations.to_vec();
        for row in &mut rows {
            row.outcome_model_evidence = nuisance_digest;
            for action in &mut row.actions {
                action.predicted_outcome = FixedQ32::ZERO;
            }
        }
        // Original mu, pi, chosen action, observed Y and source evidence survive
        // unchanged. Unknown Y and any unsupported positive pi fail closed.
        let point =
            crate::estimate_ope(plan, &rows).map_err(DatasetIndependentIpsErrorV1::Estimate)?;
        let tag = [match side {
            EvaluationPolicySideV1::Baseline => 0,
            EvaluationPolicySideV1::Candidate => 1,
        }];
        let evidence_digest = Digest32::of_parts(&[
            b"hepta.ope.IpsOnlyDatasetIndependentV1.receipt.v1",
            &tag,
            self.digest.as_array(),
            nuisance_digest.as_array(),
            point.evidence_digest.as_array(),
        ]);
        Ok(DatasetIndependentIpsReceiptV1 {
            point,
            schema: IpsEstimatorSchemaV1::IpsOnlyDatasetIndependentConstantZeroV1,
            source_digest: self.digest,
            nuisance_digest,
            evidence_digest,
        })
    }
}

#[cfg(test)]
#[path = "ips_dataset_independent_tests.rs"]
mod tests;
