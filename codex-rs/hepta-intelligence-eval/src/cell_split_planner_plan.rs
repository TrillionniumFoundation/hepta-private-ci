use super::build::*;
use super::*;
use crate::CellSplitProposalSignalInputV1;

/// Immutable owner context for references that cannot be invented from a
/// trigger. In production these digests are resolved from the parent artifact,
/// organ and circuit registries before the planner is called.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitPlannerContextV1 {
    pub parent_scope_digest: Digest32,
    pub parent_definition_digest: Digest32,
    pub parent_input_port_digest: Digest32,
    pub parent_output_port_digest: Digest32,
    pub circuit_route_digest: Digest32,
    pub abi_digest: Digest32,
    pub base_digest: Digest32,
    pub organ_adapter_digest: Digest32,
    pub state_schema_digest: Digest32,
    pub compatibility_digest: Digest32,
    pub no_change_baseline_id: StableId,
    pub evaluation_id: StableId,
    pub rollback_predecessor_digest: Digest32,
}

impl CellSplitPlannerContextV1 {
    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-split.planner-context.v1".to_vec();
        for digest in [
            self.parent_scope_digest,
            self.parent_definition_digest,
            self.parent_input_port_digest,
            self.parent_output_port_digest,
            self.circuit_route_digest,
            self.abi_digest,
            self.base_digest,
            self.organ_adapter_digest,
            self.state_schema_digest,
            self.compatibility_digest,
            self.rollback_predecessor_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        push_id(&mut bytes, &self.no_change_baseline_id);
        push_id(&mut bytes, &self.evaluation_id);
        Digest32::of_bytes(&bytes)
    }

    pub fn validate(&self) -> Result<(), CellSplitPlannerErrorV1> {
        for digest in [
            self.parent_scope_digest,
            self.parent_definition_digest,
            self.parent_input_port_digest,
            self.parent_output_port_digest,
            self.circuit_route_digest,
            self.abi_digest,
            self.base_digest,
            self.organ_adapter_digest,
            self.state_schema_digest,
            self.compatibility_digest,
            self.rollback_predecessor_digest,
        ] {
            if digest.is_zero() {
                return Err(CellSplitPlannerErrorV1::InvalidContext);
            }
        }
        if self.no_change_baseline_id.as_str().is_empty() || self.evaluation_id.as_str().is_empty()
        {
            return Err(CellSplitPlannerErrorV1::InvalidContext);
        }
        Ok(())
    }
}

/// Evaluate telemetry against policy and emit the exact signal consumed by
/// [`CellSplitProposalSourceV1`]. Trigger priority is fixed and replayable:
/// utility regression, then task coverage, then resource pressure.
pub fn cell_split_signal_from_telemetry_v1(
    telemetry: &CellSplitTelemetryObservationV1,
    policy: &CellSplitProposalPolicyV1,
) -> Result<CellSplitProposalSignalV1, CellSplitPlannerErrorV1> {
    telemetry.validate()?;
    policy.validate()?;
    let trigger = if utility_regressed(telemetry, policy) {
        CellSplitProposalTriggerV1::UtilityRegression
    } else if task_coverage_opportunity(telemetry, policy) {
        CellSplitProposalTriggerV1::TaskCoverageOpportunity
    } else if resource_pressure(telemetry, policy) {
        CellSplitProposalTriggerV1::ResourcePressure
    } else {
        return Err(CellSplitPlannerErrorV1::NoTrigger);
    };
    CellSplitProposalSignalV1::new(CellSplitProposalSignalInputV1 {
        parent_cell_id: telemetry.parent_cell_id.clone(),
        parent_generation: telemetry.parent_generation,
        parent_bundle_digest: telemetry.parent_bundle_digest,
        trigger,
        trigger_evidence_digest: telemetry.content_digest(),
        policy_digest: policy.policy_digest(),
        observation_sequence: telemetry.observation_sequence,
        observed_at_micros: telemetry.observed_at_micros,
    })
    .map_err(CellSplitPlannerErrorV1::Signal)
}

/// Source adapter boundary. A production implementation must bind the returned
/// observation to a signed, durable telemetry record before the planner is
/// admitted. The in-memory implementation is useful only for source tests.
pub trait CellSplitTelemetrySourceV1 {
    type Error: fmt::Display;

    fn observe(
        &mut self,
        parent_cell_id: &StableId,
    ) -> Result<CellSplitTelemetryObservationV1, Self::Error>;
}

pub fn collect_cell_split_signal_v1<Source>(
    source: &mut Source,
    parent_cell_id: &StableId,
    policy: &CellSplitProposalPolicyV1,
) -> Result<CellSplitProposalSignalV1, CellSplitPlannerErrorV1>
where
    Source: CellSplitTelemetrySourceV1,
{
    let telemetry = source
        .observe(parent_cell_id)
        .map_err(|error| CellSplitPlannerErrorV1::TelemetrySource(error.to_string()))?;
    if telemetry.parent_cell_id != *parent_cell_id {
        return Err(CellSplitPlannerErrorV1::Binding("telemetry parent"));
    }
    cell_split_signal_from_telemetry_v1(&telemetry, policy)
}

/// Deterministic, policy-governed plan synthesizer. It is intentionally
/// separate from proposal emission: the caller must supply registry-resolved
/// context and an admitted policy, and the resulting plan is still only an
/// evaluation subject until an independent evaluator supplies receipts.
pub struct CellSplitGovernedPlannerV1;

impl CellSplitGovernedPlannerV1 {
    pub fn synthesize(
        signal: &CellSplitProposalSignalV1,
        policy: &CellSplitProposalPolicyV1,
        context: &CellSplitPlannerContextV1,
        telemetry: &CellSplitTelemetryObservationV1,
    ) -> Result<CellSplitV1, CellSplitPlannerErrorV1> {
        signal
            .verify_digest()
            .map_err(CellSplitPlannerErrorV1::Signal)?;
        telemetry.validate()?;
        policy.validate()?;
        context.validate()?;
        if signal.policy_digest != policy.policy_digest()
            || signal.parent_cell_id != telemetry.parent_cell_id
            || signal.parent_generation != telemetry.parent_generation
            || signal.parent_bundle_digest != telemetry.parent_bundle_digest
            || signal.trigger_evidence_digest != telemetry.content_digest()
        {
            return Err(CellSplitPlannerErrorV1::Binding("signal policy/telemetry"));
        }
        let expected_signal = cell_split_signal_from_telemetry_v1(telemetry, policy)?;
        if expected_signal != *signal {
            return Err(CellSplitPlannerErrorV1::Binding("signal replay"));
        }
        let successor_generation = signal
            .parent_generation
            .next()
            .map_err(|_| CellSplitPlannerErrorV1::GenerationOverflow)?;
        let context_digest = context.content_digest();
        let split_id = stable_id_from_parts("cell-split", signal.signal_digest(), context_digest)?;
        let children = build_children(signal, policy, successor_generation)?;
        let inheritance = build_inheritance(signal, policy, context, &children);
        let state = build_state(signal, policy, context);
        let ports = build_ports(signal, policy, context, &children);
        let resources = build_resources(telemetry, policy)?;
        let retirement = CellParentRetirementPlanV1 {
            disposition: policy.parent_disposition,
            drain_watermark_digest: derive_digest("drain-watermark", signal, /*ordinal*/ 0),
            tombstone_digest: derive_digest("tombstone", signal, /*ordinal*/ 0),
            deletion_lineage_digest: derive_digest("deletion-lineage", signal, /*ordinal*/ 0),
            rollback_digest: derive_digest("rollback", signal, /*ordinal*/ 0),
        };
        let evaluation = CellSplitEvaluationBindingV1 {
            no_change_baseline_id: context.no_change_baseline_id.clone(),
            evaluation_id: context.evaluation_id.clone(),
            evaluator_id: policy.evaluator_id.clone(),
            evaluation_receipt_digest: Digest32::ZERO,
            retention_receipt_digest: Digest32::ZERO,
            negative_transfer_receipt_digest: Digest32::ZERO,
            cost_receipt_digest: Digest32::ZERO,
        };
        let split = CellSplitV1 {
            split_id,
            proposer_id: policy.proposer_id.clone(),
            evaluator_id: policy.evaluator_id.clone(),
            parent_cell_id: signal.parent_cell_id.clone(),
            organ_id: policy.organ_id.clone(),
            parent_scope_digest: context.parent_scope_digest,
            predecessor_generation: signal.parent_generation,
            successor_generation,
            parent_definition_digest: context.parent_definition_digest,
            parent_bundle_digest: signal.parent_bundle_digest,
            children,
            inheritance,
            state,
            ports,
            resources,
            retirement,
            evaluation,
            rollback_predecessor_digest: context.rollback_predecessor_digest,
            evidence_digest: derive_plan_digest(
                "plan-evidence",
                signal,
                context_digest,
                policy.policy_digest(),
            ),
        };
        split
            .validate_plan()
            .map_err(CellSplitPlannerErrorV1::Contract)?;
        Ok(split)
    }
}

fn utility_regressed(
    telemetry: &CellSplitTelemetryObservationV1,
    policy: &CellSplitProposalPolicyV1,
) -> bool {
    telemetry
        .baseline_utility_q24
        .checked_sub(telemetry.observed_utility_q24)
        .is_some_and(|delta| delta >= policy.utility_regression_threshold_q24)
}

fn task_coverage_opportunity(
    telemetry: &CellSplitTelemetryObservationV1,
    policy: &CellSplitProposalPolicyV1,
) -> bool {
    telemetry
        .target_task_coverage_ppm
        .checked_sub(telemetry.observed_task_coverage_ppm)
        .is_some_and(|gap| gap >= policy.task_coverage_gap_ppm)
}

fn resource_pressure(
    telemetry: &CellSplitTelemetryObservationV1,
    policy: &CellSplitProposalPolicyV1,
) -> bool {
    telemetry.p95_latency_micros >= policy.latency_pressure_micros
        || telemetry.resident_bytes >= policy.resident_pressure_bytes
}
