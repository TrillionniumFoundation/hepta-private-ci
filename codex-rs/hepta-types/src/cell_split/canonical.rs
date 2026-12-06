use crate::Digest32;
use crate::StableId;

use super::CellBundleInheritanceV1;
use super::CellBundleModeV1;
use super::CellCachePolicyV1;
use super::CellChildV1;
use super::CellInFlightPolicyV1;
use super::CellParentDispositionV1;
use super::CellPortCompatibilityV1;
use super::CellRouteModeV1;
use super::CellSplitContractErrorV1;
use super::CellSplitV1;
use super::CellStateSplitPlanV1;
use super::CellStateTransformKindV1;

impl CellSplitV1 {
    /// Canonical digest for the complete, post-evaluation split record.
    /// The method validates first, so malformed records cannot acquire a
    /// final content digest.
    pub fn content_digest(&self) -> Result<Digest32, CellSplitContractErrorV1> {
        self.validate()?;
        Ok(Digest32::of_bytes(&self.digest_preimage(
            b"hepta.learning.cell-split.v1",
            /*include_evaluation_receipts*/ true,
        )))
    }

    /// Stable identity for a structurally valid split before independent
    /// evaluation has produced its receipts. The final evaluation receipts are
    /// intentionally excluded from this preimage.
    pub fn evaluation_subject_digest(&self) -> Result<Digest32, CellSplitContractErrorV1> {
        self.validate_plan()?;
        Ok(Digest32::of_bytes(&self.digest_preimage(
            b"hepta.learning.cell-split.evaluation-subject.v1",
            /*include_evaluation_receipts*/ false,
        )))
    }

    fn digest_preimage(&self, domain: &[u8], include_evaluation_receipts: bool) -> Vec<u8> {
        let mut bytes = domain.to_vec();
        push_id(&mut bytes, &self.split_id);
        push_id(&mut bytes, &self.proposer_id);
        push_id(&mut bytes, &self.evaluator_id);
        push_id(&mut bytes, &self.parent_cell_id);
        push_id(&mut bytes, &self.organ_id);
        for digest in [
            self.parent_scope_digest,
            self.parent_definition_digest,
            self.parent_bundle_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.predecessor_generation.get().to_be_bytes());
        bytes.extend_from_slice(&self.successor_generation.get().to_be_bytes());
        for child in &self.children {
            encode_child(&mut bytes, child);
        }
        encode_inheritance(&mut bytes, &self.inheritance);
        encode_state(&mut bytes, &self.state);
        encode_ports(&mut bytes, &self.ports);
        for value in [
            self.resources.inference_latency_micros,
            self.resources.training_steps,
            self.resources.communication_bytes,
            self.resources.migration_bytes,
            self.resources.evaluation_steps,
            self.resources.resident_bytes,
            self.resources.checkpoint_bytes,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes.push(self.retirement.disposition.tag());
        for digest in [
            self.retirement.drain_watermark_digest,
            self.retirement.tombstone_digest,
            self.retirement.deletion_lineage_digest,
            self.retirement.rollback_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        if include_evaluation_receipts {
            for digest in [
                self.evaluation.evaluation_receipt_digest,
                self.evaluation.retention_receipt_digest,
                self.evaluation.negative_transfer_receipt_digest,
                self.evaluation.cost_receipt_digest,
            ] {
                bytes.extend_from_slice(digest.as_array());
            }
        }
        for digest in [self.rollback_predecessor_digest, self.evidence_digest] {
            bytes.extend_from_slice(digest.as_array());
        }
        push_id(&mut bytes, &self.evaluation.no_change_baseline_id);
        push_id(&mut bytes, &self.evaluation.evaluation_id);
        push_id(&mut bytes, &self.evaluation.evaluator_id);
        bytes
    }
}

impl CellBundleModeV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::SharedImmutable => 0,
            Self::CloneMutable => 1,
            Self::Reset => 2,
            Self::Distill => 3,
        }
    }
}

impl CellStateTransformKindV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Copy => 0,
            Self::Partition => 1,
            Self::Reset => 2,
            Self::Custom => 3,
        }
    }
}

impl CellCachePolicyV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Drop => 0,
            Self::Partition => 1,
            Self::Revalidate => 2,
        }
    }
}

impl CellRouteModeV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Exclusive => 0,
        }
    }
}

impl CellInFlightPolicyV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Drain => 0,
            Self::Reassign => 1,
            Self::Cancel => 2,
        }
    }
}

impl CellParentDispositionV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Retire => 0,
            Self::Quarantine => 1,
            Self::KeepShadow => 2,
        }
    }
}

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    let raw = id.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}

fn push_digest(bytes: &mut Vec<u8>, digest: Digest32) {
    bytes.extend_from_slice(digest.as_array());
}

fn encode_child(bytes: &mut Vec<u8>, child: &CellChildV1) {
    push_id(bytes, &child.child_cell_id);
    bytes.extend_from_slice(&child.child_generation.get().to_be_bytes());
    for digest in [
        child.child_scope_digest,
        child.lineage_digest,
        child.child_definition_digest,
        child.child_bundle_digest,
        child.dataset_partition_digest,
        child.task_objective_digest,
        child.route_predicate_digest,
        child.fallback_route_digest,
    ] {
        push_digest(bytes, digest);
    }
    bytes.push(child.route_mode.tag());
}

fn encode_inheritance(bytes: &mut Vec<u8>, value: &CellBundleInheritanceV1) {
    bytes.extend_from_slice(&[
        value.base_mode.tag(),
        value.organ_adapter_mode.tag(),
        value.cell_adapter_mode.tag(),
        value.head_mode.tag(),
    ]);
    push_digest(bytes, value.compatibility_digest);
    bytes.extend_from_slice(&(value.children.len() as u32).to_be_bytes());
    for child in &value.children {
        push_id(bytes, &child.child_cell_id);
        for digest in [
            child.base_digest,
            child.organ_adapter_digest,
            child.cell_adapter_digest,
            child.head_digest,
            child.compatibility_digest,
        ] {
            push_digest(bytes, digest);
        }
    }
}

fn encode_state(bytes: &mut Vec<u8>, value: &CellStateSplitPlanV1) {
    for state in [value.recurrent, value.eligibility, value.optimizer] {
        bytes.push(state.kind.tag());
        push_digest(bytes, state.source_schema_digest);
        push_digest(bytes, state.target_schema_digest);
        push_digest(bytes, state.mapping_digest);
    }
    bytes.push(value.cache_policy.tag());
    bytes.push(value.in_flight_policy.tag());
    push_digest(bytes, value.state_evidence_digest);
}

fn encode_ports(bytes: &mut Vec<u8>, value: &CellPortCompatibilityV1) {
    for digest in [
        value.parent_input_port_digest,
        value.parent_output_port_digest,
        value.circuit_route_digest,
        value.abi_digest,
    ] {
        push_digest(bytes, digest);
    }
    bytes.extend_from_slice(&(value.children.len() as u32).to_be_bytes());
    for child in &value.children {
        push_id(bytes, &child.child_cell_id);
        for digest in [
            child.input_port_digest,
            child.output_port_digest,
            child.termination_port_digest,
            child.compatibility_digest,
        ] {
            push_digest(bytes, digest);
        }
    }
}
