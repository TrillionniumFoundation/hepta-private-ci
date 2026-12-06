use std::collections::BTreeSet;

use crate::Digest32;
use crate::StableId;

use super::CellBundleInheritanceV1;
use super::CellBundleModeV1;
use super::CellChildV1;
use super::CellInFlightPolicyV1;
use super::CellParentDispositionV1;
use super::CellPortCompatibilityV1;
use super::CellResourceDeltaV1;
use super::CellRouteModeV1;
use super::CellSplitContractErrorV1;
use super::CellSplitV1;
use super::CellStateSplitPlanV1;
use super::CellStateTransformKindV1;
use super::CellStateTransformV1;
use super::MAX_CELL_SPLIT_CHILDREN_V1;

const MAX_CELL_SPLIT_RESOURCE_UNITS_V1: u64 = 1_u64 << 60;

impl CellSplitV1 {
    /// Validate the complete split plan before evaluation receipts exist.
    ///
    /// This validates structure, ownership, state transforms, routes, ports,
    /// resources and retirement policy, but deliberately does not require the
    /// receipts produced by the independent evaluator after the plan runs.
    pub fn validate_plan(&self) -> Result<(), CellSplitContractErrorV1> {
        for (label, id) in [
            ("split", &self.split_id),
            ("proposer", &self.proposer_id),
            ("evaluator", &self.evaluator_id),
            ("parent cell", &self.parent_cell_id),
            ("organ", &self.organ_id),
            ("baseline", &self.evaluation.no_change_baseline_id),
            ("evaluation", &self.evaluation.evaluation_id),
            ("evaluation evaluator", &self.evaluation.evaluator_id),
        ] {
            if id.as_str().is_empty() {
                return Err(CellSplitContractErrorV1::EmptyId(label));
            }
        }
        if self.proposer_id == self.evaluator_id || self.proposer_id == self.evaluation.evaluator_id
        {
            return Err(CellSplitContractErrorV1::EvaluatorEqualsProposer);
        }
        if self.evaluator_id != self.evaluation.evaluator_id {
            return Err(CellSplitContractErrorV1::EvaluatorBindingMismatch);
        }
        for (label, digest) in [
            ("parent scope", self.parent_scope_digest),
            ("parent definition", self.parent_definition_digest),
            ("parent bundle", self.parent_bundle_digest),
            (
                "bundle compatibility",
                self.inheritance.compatibility_digest,
            ),
            ("port route", self.ports.circuit_route_digest),
            ("port ABI", self.ports.abi_digest),
            (
                "parent drain watermark",
                self.retirement.drain_watermark_digest,
            ),
            ("parent tombstone", self.retirement.tombstone_digest),
            ("deletion lineage", self.retirement.deletion_lineage_digest),
            ("rollback", self.retirement.rollback_digest),
            ("rollback predecessor", self.rollback_predecessor_digest),
            ("evidence", self.evidence_digest),
        ] {
            require_digest(digest, label)?;
        }
        if self.predecessor_generation.next() != Ok(self.successor_generation) {
            return Err(CellSplitContractErrorV1::GenerationNotExactSuccessor);
        }

        let count = self.children.len();
        if !(2..=MAX_CELL_SPLIT_CHILDREN_V1).contains(&count) {
            return Err(CellSplitContractErrorV1::ChildCount);
        }
        let mut child_ids = BTreeSet::new();
        let mut child_scopes = BTreeSet::new();
        let mut dataset_partitions = BTreeSet::new();
        let mut route_predicates = BTreeSet::new();
        let mut previous = None;
        for child in &self.children {
            if child.child_cell_id == self.parent_cell_id
                || !child_ids.insert(child.child_cell_id.clone())
            {
                return Err(CellSplitContractErrorV1::DuplicateChild(
                    child.child_cell_id.clone(),
                ));
            }
            if previous.is_some_and(|id| id >= &child.child_cell_id) {
                return Err(CellSplitContractErrorV1::ChildOrder);
            }
            previous = Some(&child.child_cell_id);
            if !child_scopes.insert(child.child_scope_digest)
                || !dataset_partitions.insert(child.dataset_partition_digest)
                || !route_predicates.insert(child.route_predicate_digest)
            {
                return Err(CellSplitContractErrorV1::InvalidRoutePartition);
            }
            if child.child_generation != self.successor_generation {
                return Err(CellSplitContractErrorV1::ChildGenerationMismatch);
            }
            validate_child(child)?;
        }

        self.inheritance.validate(&child_ids)?;
        self.ports.validate(&child_ids)?;
        self.state.validate()?;
        if self.retirement.disposition == CellParentDispositionV1::Retire
            && self.state.in_flight_policy == CellInFlightPolicyV1::Cancel
        {
            return Err(CellSplitContractErrorV1::InvalidRetirementPlan);
        }
        self.resources.validate()?;
        self.validate_route_partition()?;
        Ok(())
    }

    /// Validate the complete, post-evaluation split record.
    pub fn validate(&self) -> Result<(), CellSplitContractErrorV1> {
        self.validate_plan()?;
        for (label, digest) in [
            (
                "evaluation receipt",
                self.evaluation.evaluation_receipt_digest,
            ),
            (
                "retention receipt",
                self.evaluation.retention_receipt_digest,
            ),
            (
                "negative transfer receipt",
                self.evaluation.negative_transfer_receipt_digest,
            ),
            ("cost receipt", self.evaluation.cost_receipt_digest),
        ] {
            require_digest(digest, label)?;
        }
        Ok(())
    }

    fn validate_route_partition(&self) -> Result<(), CellSplitContractErrorV1> {
        if self
            .children
            .iter()
            .any(|child| child.route_mode != CellRouteModeV1::Exclusive)
        {
            return Err(CellSplitContractErrorV1::InvalidRoutePartition);
        }
        Ok(())
    }
}

impl CellStateTransformV1 {
    fn validate(&self, label: &'static str) -> Result<(), CellSplitContractErrorV1> {
        require_digest(self.source_schema_digest, label)?;
        require_digest(self.target_schema_digest, label)?;
        match self.kind {
            CellStateTransformKindV1::Partition | CellStateTransformKindV1::Custom => {
                require_digest(self.mapping_digest, label)?;
            }
            CellStateTransformKindV1::Copy | CellStateTransformKindV1::Reset => {
                if !self.mapping_digest.is_zero() {
                    return Err(CellSplitContractErrorV1::UnexpectedTransformDigest(label));
                }
            }
        }
        Ok(())
    }
}

impl CellStateSplitPlanV1 {
    fn validate(&self) -> Result<(), CellSplitContractErrorV1> {
        self.recurrent.validate("recurrent state")?;
        self.eligibility.validate("eligibility state")?;
        self.optimizer.validate("optimizer state")?;
        require_digest(self.state_evidence_digest, "state evidence")
    }
}

impl CellResourceDeltaV1 {
    fn validate(&self) -> Result<(), CellSplitContractErrorV1> {
        let total = self
            .inference_latency_micros
            .checked_add(self.training_steps)
            .and_then(|value| value.checked_add(self.communication_bytes))
            .and_then(|value| value.checked_add(self.migration_bytes))
            .and_then(|value| value.checked_add(self.evaluation_steps))
            .and_then(|value| value.checked_add(self.resident_bytes))
            .and_then(|value| value.checked_add(self.checkpoint_bytes))
            .ok_or(CellSplitContractErrorV1::ResourceOverflow)?;
        if total > MAX_CELL_SPLIT_RESOURCE_UNITS_V1 {
            return Err(CellSplitContractErrorV1::ResourceOverflow);
        }
        Ok(())
    }
}

impl CellBundleInheritanceV1 {
    fn validate(&self, child_ids: &BTreeSet<StableId>) -> Result<(), CellSplitContractErrorV1> {
        require_digest(self.compatibility_digest, "bundle compatibility")?;
        if self.children.len() != child_ids.len() {
            return Err(CellSplitContractErrorV1::ChildCount);
        }
        let mut seen = BTreeSet::new();
        let mut previous = None;
        for binding in &self.children {
            if !child_ids.contains(&binding.child_cell_id)
                || !seen.insert(binding.child_cell_id.clone())
            {
                return Err(CellSplitContractErrorV1::ChildBinding(
                    binding.child_cell_id.clone(),
                ));
            }
            if previous.is_some_and(|id| id >= &binding.child_cell_id) {
                return Err(CellSplitContractErrorV1::ChildOrder);
            }
            previous = Some(&binding.child_cell_id);
            for (label, digest) in [
                ("base", binding.base_digest),
                ("organ adapter", binding.organ_adapter_digest),
                ("cell adapter", binding.cell_adapter_digest),
                ("head", binding.head_digest),
                ("bundle compatibility", binding.compatibility_digest),
            ] {
                require_digest(digest, label)?;
            }
        }
        if seen.len() != child_ids.len() || seen.iter().any(|id| !child_ids.contains(id)) {
            return Err(CellSplitContractErrorV1::MissingChildBinding);
        }
        validate_shared_mode(
            self.base_mode,
            self.children.iter().map(|binding| binding.base_digest),
            "base",
        )?;
        validate_shared_mode(
            self.organ_adapter_mode,
            self.children
                .iter()
                .map(|binding| binding.organ_adapter_digest),
            "organ adapter",
        )?;
        Ok(())
    }
}

impl CellPortCompatibilityV1 {
    fn validate(&self, child_ids: &BTreeSet<StableId>) -> Result<(), CellSplitContractErrorV1> {
        for (label, digest) in [
            ("parent input port", self.parent_input_port_digest),
            ("parent output port", self.parent_output_port_digest),
            ("circuit route", self.circuit_route_digest),
            ("port ABI", self.abi_digest),
        ] {
            require_digest(digest, label)?;
        }
        if self.children.len() != child_ids.len() {
            return Err(CellSplitContractErrorV1::ChildCount);
        }
        let mut seen = BTreeSet::new();
        let mut previous = None;
        for binding in &self.children {
            if !child_ids.contains(&binding.child_cell_id)
                || !seen.insert(binding.child_cell_id.clone())
            {
                return Err(CellSplitContractErrorV1::PortBinding(
                    binding.child_cell_id.clone(),
                ));
            }
            if previous.is_some_and(|id| id >= &binding.child_cell_id) {
                return Err(CellSplitContractErrorV1::ChildOrder);
            }
            previous = Some(&binding.child_cell_id);
            for (label, digest) in [
                ("child input port", binding.input_port_digest),
                ("child output port", binding.output_port_digest),
                ("child termination port", binding.termination_port_digest),
                ("child port compatibility", binding.compatibility_digest),
            ] {
                require_digest(digest, label)?;
            }
        }
        if seen.len() != child_ids.len() || seen.iter().any(|id| !child_ids.contains(id)) {
            return Err(CellSplitContractErrorV1::MissingPortBinding);
        }
        Ok(())
    }
}

fn validate_shared_mode(
    mode: CellBundleModeV1,
    mut digests: impl Iterator<Item = Digest32>,
    label: &'static str,
) -> Result<(), CellSplitContractErrorV1> {
    if mode != CellBundleModeV1::SharedImmutable {
        return Ok(());
    }
    let Some(first) = digests.next() else {
        return Err(CellSplitContractErrorV1::InheritanceModeMismatch(label));
    };
    if digests.any(|digest| digest != first) {
        return Err(CellSplitContractErrorV1::InheritanceModeMismatch(label));
    }
    Ok(())
}

fn validate_child(child: &CellChildV1) -> Result<(), CellSplitContractErrorV1> {
    for (label, digest) in [
        ("child scope", child.child_scope_digest),
        ("child lineage", child.lineage_digest),
        ("child definition", child.child_definition_digest),
        ("child bundle", child.child_bundle_digest),
        ("dataset partition", child.dataset_partition_digest),
        ("task objective", child.task_objective_digest),
        ("route predicate", child.route_predicate_digest),
        ("fallback route", child.fallback_route_digest),
    ] {
        require_digest(digest, label)?;
    }
    Ok(())
}

pub(super) fn require_digest(
    digest: Digest32,
    label: &'static str,
) -> Result<(), CellSplitContractErrorV1> {
    if digest.is_zero() {
        Err(CellSplitContractErrorV1::EmptyDigest(label))
    } else {
        Ok(())
    }
}
