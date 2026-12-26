use super::*;

pub(super) fn build_children(
    signal: &CellSplitProposalSignalV1,
    policy: &CellSplitProposalPolicyV1,
    generation: Generation,
) -> Result<Vec<CellChildV1>, CellSplitPlannerErrorV1> {
    (0..policy.child_count)
        .map(|index| {
            let ordinal = u16::from(index) + 1;
            let id = StableId::new(format!("{}.{ordinal:02}", policy.child_id_prefix))
                .map_err(|_| CellSplitPlannerErrorV1::InvalidPolicy)?;
            Ok(CellChildV1 {
                child_cell_id: id,
                child_generation: generation,
                child_scope_digest: derive_digest("child-scope", signal, index),
                lineage_digest: derive_digest("child-lineage", signal, index),
                child_definition_digest: derive_digest("child-definition", signal, index),
                child_bundle_digest: derive_digest("child-bundle", signal, index),
                dataset_partition_digest: derive_digest("dataset-partition", signal, index),
                task_objective_digest: derive_digest("task-objective", signal, index),
                route_predicate_digest: derive_digest("route-predicate", signal, index),
                fallback_route_digest: derive_digest("fallback-route", signal, index),
                route_mode: CellRouteModeV1::Exclusive,
            })
        })
        .collect()
}

pub(super) fn build_inheritance(
    signal: &CellSplitProposalSignalV1,
    policy: &CellSplitProposalPolicyV1,
    context: &CellSplitPlannerContextV1,
    children: &[CellChildV1],
) -> CellBundleInheritanceV1 {
    let children = children
        .iter()
        .enumerate()
        .map(|(index, child)| CellBundleBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            base_digest: inherited_component_digest(
                policy.base_mode,
                context.base_digest,
                "base-child",
                signal,
                index as u8,
            ),
            organ_adapter_digest: inherited_component_digest(
                policy.organ_adapter_mode,
                context.organ_adapter_digest,
                "organ-adapter-child",
                signal,
                index as u8,
            ),
            cell_adapter_digest: inherited_component_digest(
                policy.cell_adapter_mode,
                derive_digest("cell-adapter-shared", signal, /*ordinal*/ 0),
                "cell-adapter",
                signal,
                index as u8,
            ),
            head_digest: inherited_component_digest(
                policy.head_mode,
                derive_digest("head-shared", signal, /*ordinal*/ 0),
                "head",
                signal,
                index as u8,
            ),
            compatibility_digest: derive_digest("bundle-child-compatibility", signal, index as u8),
        })
        .collect();
    CellBundleInheritanceV1 {
        base_mode: policy.base_mode,
        organ_adapter_mode: policy.organ_adapter_mode,
        cell_adapter_mode: policy.cell_adapter_mode,
        head_mode: policy.head_mode,
        compatibility_digest: context.compatibility_digest,
        children,
    }
}

pub(super) fn inherited_component_digest(
    mode: CellBundleModeV1,
    shared_digest: Digest32,
    child_domain: &str,
    signal: &CellSplitProposalSignalV1,
    index: u8,
) -> Digest32 {
    match mode {
        CellBundleModeV1::SharedImmutable => shared_digest,
        CellBundleModeV1::CloneMutable | CellBundleModeV1::Reset | CellBundleModeV1::Distill => {
            derive_digest(child_domain, signal, index)
        }
    }
}

pub(super) fn build_state(
    signal: &CellSplitProposalSignalV1,
    policy: &CellSplitProposalPolicyV1,
    context: &CellSplitPlannerContextV1,
) -> CellStateSplitPlanV1 {
    let transform = |label: &str, kind: CellStateTransformKindV1| CellStateTransformV1 {
        kind,
        source_schema_digest: context.state_schema_digest,
        target_schema_digest: if kind == CellStateTransformKindV1::Copy {
            context.state_schema_digest
        } else {
            derive_digest(label, signal, /*ordinal*/ 0)
        },
        mapping_digest: match kind {
            CellStateTransformKindV1::Partition | CellStateTransformKindV1::Custom => {
                derive_digest("state-mapping", signal, /*ordinal*/ 0)
            }
            CellStateTransformKindV1::Copy | CellStateTransformKindV1::Reset => Digest32::ZERO,
        },
    };
    CellStateSplitPlanV1 {
        recurrent: transform("recurrent-target-schema", policy.recurrent_transform),
        eligibility: transform("eligibility-target-schema", policy.eligibility_transform),
        optimizer: transform("optimizer-target-schema", policy.optimizer_transform),
        cache_policy: policy.cache_policy,
        in_flight_policy: policy.in_flight_policy,
        state_evidence_digest: derive_digest("state-evidence", signal, /*ordinal*/ 0),
    }
}

pub(super) fn build_ports(
    signal: &CellSplitProposalSignalV1,
    _policy: &CellSplitProposalPolicyV1,
    context: &CellSplitPlannerContextV1,
    children: &[CellChildV1],
) -> CellPortCompatibilityV1 {
    let children = children
        .iter()
        .enumerate()
        .map(|(index, child)| CellChildPortBindingV1 {
            child_cell_id: child.child_cell_id.clone(),
            input_port_digest: derive_digest("child-input-port", signal, index as u8),
            output_port_digest: derive_digest("child-output-port", signal, index as u8),
            termination_port_digest: derive_digest("child-termination-port", signal, index as u8),
            compatibility_digest: derive_digest("child-port-compatibility", signal, index as u8),
        })
        .collect();
    CellPortCompatibilityV1 {
        parent_input_port_digest: context.parent_input_port_digest,
        parent_output_port_digest: context.parent_output_port_digest,
        circuit_route_digest: context.circuit_route_digest,
        abi_digest: context.abi_digest,
        children,
    }
}

pub(super) fn build_resources(
    telemetry: &CellSplitTelemetryObservationV1,
    policy: &CellSplitProposalPolicyV1,
) -> Result<CellResourceDeltaV1, CellSplitPlannerErrorV1> {
    let count = u64::from(policy.child_count);
    let resident_bytes = telemetry
        .resident_bytes
        .checked_add(
            policy
                .resident_bytes_per_child
                .checked_mul(count)
                .ok_or(CellSplitPlannerErrorV1::ResourceOverflow)?,
        )
        .ok_or(CellSplitPlannerErrorV1::ResourceOverflow)?;
    let checkpoint_bytes = telemetry
        .resident_bytes
        .checked_add(
            policy
                .checkpoint_bytes_per_child
                .checked_mul(count)
                .ok_or(CellSplitPlannerErrorV1::ResourceOverflow)?,
        )
        .ok_or(CellSplitPlannerErrorV1::ResourceOverflow)?;
    let communication_bytes = telemetry
        .communication_bytes
        .checked_add(
            policy
                .communication_bytes_per_child
                .checked_mul(count)
                .ok_or(CellSplitPlannerErrorV1::ResourceOverflow)?,
        )
        .ok_or(CellSplitPlannerErrorV1::ResourceOverflow)?;
    let migration_bytes = telemetry
        .migration_bytes
        .checked_add(
            policy
                .migration_bytes_per_child
                .checked_mul(count)
                .ok_or(CellSplitPlannerErrorV1::ResourceOverflow)?,
        )
        .ok_or(CellSplitPlannerErrorV1::ResourceOverflow)?;
    let training_steps = policy
        .training_steps_per_child
        .checked_mul(count)
        .ok_or(CellSplitPlannerErrorV1::ResourceOverflow)?;
    let evaluation_steps = policy
        .evaluation_steps_per_child
        .checked_mul(count)
        .ok_or(CellSplitPlannerErrorV1::ResourceOverflow)?;
    let resources = CellResourceDeltaV1 {
        inference_latency_micros: telemetry.p95_latency_micros,
        training_steps,
        communication_bytes,
        migration_bytes,
        evaluation_steps,
        resident_bytes,
        checkpoint_bytes,
    };
    resources
        .validate_for_planner()
        .map_err(|_| CellSplitPlannerErrorV1::ResourceOverflow)?;
    Ok(resources)
}

pub(super) fn derive_digest(
    domain: &str,
    signal: &CellSplitProposalSignalV1,
    ordinal: u8,
) -> Digest32 {
    let mut bytes = b"hepta.learning.cell-split.plan-reference.v1".to_vec();
    bytes.extend_from_slice(domain.as_bytes());
    bytes.push(/*value*/ 0);
    bytes.extend_from_slice(signal.signal_digest().as_array());
    bytes.push(ordinal);
    Digest32::of_bytes(&bytes)
}

pub(super) fn stable_id_from_parts(
    prefix: &str,
    first: Digest32,
    second: Digest32,
) -> Result<StableId, CellSplitPlannerErrorV1> {
    let digest = Digest32::of_parts(&[first.as_array(), second.as_array()]);
    StableId::new(format!("{prefix}.{}", &digest.to_string()[..16]))
        .map_err(|_| CellSplitPlannerErrorV1::InvalidContext)
}

pub(super) fn derive_plan_digest(
    domain: &str,
    signal: &CellSplitProposalSignalV1,
    context_digest: Digest32,
    policy_digest: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.learning.cell-split.plan-evidence.v1".to_vec();
    bytes.extend_from_slice(domain.as_bytes());
    bytes.push(/*value*/ 0);
    bytes.extend_from_slice(signal.signal_digest().as_array());
    bytes.extend_from_slice(context_digest.as_array());
    bytes.extend_from_slice(policy_digest.as_array());
    Digest32::of_bytes(&bytes)
}

// The resource contract keeps validation private in hepta-types because its
// public plan validator owns the full semantic record. This narrow extension
// avoids duplicating the overflow sum here while retaining the same bound.
trait ResourceValidation {
    fn validate_for_planner(&self) -> Result<(), ()>;
}

impl ResourceValidation for CellResourceDeltaV1 {
    fn validate_for_planner(&self) -> Result<(), ()> {
        let total = self
            .inference_latency_micros
            .checked_add(self.training_steps)
            .and_then(|value| value.checked_add(self.communication_bytes))
            .and_then(|value| value.checked_add(self.migration_bytes))
            .and_then(|value| value.checked_add(self.evaluation_steps))
            .and_then(|value| value.checked_add(self.resident_bytes))
            .and_then(|value| value.checked_add(self.checkpoint_bytes))
            .ok_or(())?;
        if total > (1_u64 << 60) {
            return Err(());
        }
        Ok(())
    }
}
