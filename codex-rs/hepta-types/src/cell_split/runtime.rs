use crate::Digest32;
use crate::RuntimeTopologyCandidateV1;
use crate::RuntimeTopologyDeltaV1;
use crate::RuntimeTopologyOperationV1;
use crate::StableId;

use super::CellSplitContractErrorV1;
use super::CellSplitV1;

use super::validation::require_digest;

impl CellSplitV1 {
    /// Bind the typed cell operation to the existing generic runtime topology
    /// DTOs. The root `Split` is followed by one explicit `Add` for every child,
    /// which is the shape required by `RuntimeTopologyCandidateV1` validation.
    /// The generic executor still owns admission and migration; this helper
    /// prevents a caller from silently replacing a typed cell split with an
    /// unrelated module-level `Split` delta.
    pub fn runtime_topology_deltas(
        &self,
        module_id: StableId,
        predecessor_digest: Digest32,
        candidate_digest: Digest32,
    ) -> Result<Vec<RuntimeTopologyDeltaV1>, CellSplitContractErrorV1> {
        self.validate()?;
        require_digest(predecessor_digest, "topology predecessor")?;
        require_digest(candidate_digest, "topology candidate")?;
        let split_digest = self.content_digest()?;
        let mut deltas = vec![RuntimeTopologyDeltaV1 {
            module_id,
            operation: RuntimeTopologyOperationV1::Split,
            related_module_ids: self
                .children
                .iter()
                .map(|child| child.child_cell_id.clone())
                .collect(),
            predecessor_digest,
            candidate_digest,
            evidence_digest: split_digest,
        }];
        deltas.extend(self.children.iter().map(|child| RuntimeTopologyDeltaV1 {
            module_id: child.child_cell_id.clone(),
            operation: RuntimeTopologyOperationV1::Add,
            related_module_ids: Vec::new(),
            predecessor_digest: Digest32::ZERO,
            candidate_digest: child.child_definition_digest,
            evidence_digest: child.child_bundle_digest,
        }));
        Ok(deltas)
    }

    /// Construct a validated runtime candidate containing the typed split and
    /// every required child-add delta. This still grants no selection or apply
    /// authority; it only closes the payload-to-runtime-contract binding.
    pub fn runtime_topology_candidate(
        &self,
        proposal_digest: Digest32,
        candidate_id: StableId,
        module_id: StableId,
        predecessor_digest: Digest32,
        candidate_graph_digest: Digest32,
    ) -> Result<RuntimeTopologyCandidateV1, CellSplitContractErrorV1> {
        self.validate()?;
        require_digest(proposal_digest, "topology proposal")?;
        let deltas =
            self.runtime_topology_deltas(module_id, predecessor_digest, candidate_graph_digest)?;
        let mut candidate = RuntimeTopologyCandidateV1 {
            proposal_digest,
            candidate_id,
            candidate_digest: Digest32::ZERO,
            baseline_generation: self.predecessor_generation,
            candidate_generation: self.successor_generation,
            selected_topology_digest: predecessor_digest,
            evaluation_digest: self.evaluation.evaluation_receipt_digest,
            rollback_predecessor_digest: predecessor_digest,
            changed: true,
            deltas,
        };
        candidate.candidate_digest = candidate
            .content_digest()
            .map_err(|_| CellSplitContractErrorV1::RuntimeTopologyDigest)?;
        candidate
            .validate()
            .map_err(|_| CellSplitContractErrorV1::RuntimeTopologyDigest)?;
        Ok(candidate)
    }
}
