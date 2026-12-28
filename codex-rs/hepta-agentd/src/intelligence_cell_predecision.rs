//! Capture the actual committed Cell policy before its first decision.
//! This stays inside the original bounded owner worker and retains its File.

use std::sync::Arc;
use std::time::Instant;

use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_types::Digest32;

use crate::AgentdCellScoredPolicyV1;
use crate::AgentdIntelligenceInvocationContextV1;
use crate::AgentdObservedInvocationInputV1;
use crate::SoftwarePredictionObservationV1;
use crate::cell_semantic_binding::ObservedSemanticSourceV1;
use crate::predecision_input::PreparedCanonicalPredecisionCaptureV1;

pub(crate) struct CellPredecisionV1 {
    pub(crate) capture: Option<PreparedCanonicalPredecisionCaptureV1>,
    pub(crate) prediction: Option<Arc<SoftwarePredictionObservationV1>>,
    pub(crate) context: AgentdIntelligenceInvocationContextV1,
    pub(crate) deadline: Instant,
}

pub(crate) struct CellDecisionObservationV1 {
    pub(crate) input: Option<AgentdObservedInvocationInputV1>,
    pub(crate) semantic: Option<ObservedSemanticSourceV1>,
}

pub(crate) struct CapturedCellPolicyV1 {
    pub(crate) policy: AgentdCellScoredPolicyV1,
    pub(crate) observation: Option<CellDecisionObservationV1>,
}

impl CellPredecisionV1 {
    pub(crate) fn capture(
        self,
        request: &CalibratedDecisionRequestV1,
    ) -> Result<CellDecisionObservationV1, CanonicalPortFailureV1> {
        if Instant::now() >= self.deadline {
            return Err(failure(
                CanonicalPortFailureClassV1::TimedOut,
                "original Cell predecision cutoff",
            ));
        }
        self.context.require_live().map_err(|_| {
            failure(
                CanonicalPortFailureClassV1::Rejected,
                "original Cell predecision context",
            )
        })?;
        // The old template cannot witness the policy chosen after Cell scoring.
        // A changed raw PRED confidence must fail its existing source contract.
        let semantic = self
            .prediction
            .as_ref()
            .map(|prediction| prediction.bind_source(request))
            .transpose()
            .map_err(|_| {
                failure(
                    CanonicalPortFailureClassV1::Rejected,
                    "actual Cell semantic policy input",
                )
            })?;
        let input = self
            .capture
            .map(|capture| capture.capture(request))
            .transpose()
            .map_err(|_| {
                failure(
                    CanonicalPortFailureClassV1::Indeterminate,
                    "original Cell predecision capture requires reconciliation",
                )
            })?;
        // A completed or uncertain append never buys more decision time.
        // The original owner and permit remain retained until this call ends.
        if Instant::now() >= self.deadline || self.context.require_live().is_err() {
            return Err(failure(
                CanonicalPortFailureClassV1::Indeterminate,
                "Cell predecision capture exceeded its original window",
            ));
        }
        Ok(CellDecisionObservationV1 { input, semantic })
    }
}

fn failure(class: CanonicalPortFailureClassV1, label: &str) -> CanonicalPortFailureV1 {
    CanonicalPortFailureV1 {
        class,
        evidence_digest: Digest32::of_parts(&[
            b"hepta.agentd.cell-predecision.v1\0",
            label.as_bytes(),
        ]),
    }
}
