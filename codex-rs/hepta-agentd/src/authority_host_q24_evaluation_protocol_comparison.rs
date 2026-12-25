//! Pinned matching declarations. Native Cell cost and comparison validation
//! remains mandatory; these fields do not prove training work occurred.

use super::*;
use crate::neuron_cell_evaluation_source16d::CellComparisonContractV1;
use crate::neuron_cell_evaluation_source16d::CellCostCoverageV1;
use crate::neuron_cell_evaluation_source16d::CellParameterCapacityV1;
use crate::neuron_cell_evaluation_source16d::CellRequiredCostMetricV1;
use crate::neuron_cell_evaluation_source16d::CellSelectiveUpdateV1;
use crate::neuron_cell_evaluation_source16d::CellTrainingBudgetV1;
use crate::neuron_cell_evaluation_source16d::CellTrainingObservationV1;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ComparisonData {
    candidate: ArmData,
    fixed_expert: ArmData,
    fixed_training_receipt: [u8; 32],
    metering_contract: [u8; 32],
    required_metrics: Vec<CostMetric>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct ArmData {
    total_parameters: u64,
    trainable_parameters: u64,
    maximum_active_parameters: u64,
    examples_seen: u64,
    optimizer_steps: u64,
    parameter_updates: u64,
    compute_units: u64,
    compute_unit_contract: [u8; 32],
    update_policy: [u8; 32],
    update_eligibility: [u8; 32],
    update_schedule: [u8; 32],
    maximum_parameters_per_step: u64,
    structure_before: [u8; 32],
    structure_after: [u8; 32],
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum CostMetric {
    Wall,
    Cpu,
    Energy,
    StorageRead,
    StorageWrite,
    StorageRetention,
    Communication,
}

impl ComparisonData {
    pub(super) fn require_original_training_work(
        &self,
        actual: &crate::cell_composed_q24::OriginalQ24TrainingWorkObservedV1,
    ) -> io::Result<()> {
        // These are complete plain training-work values, not evaluation
        // receipts. Keep the shared native producer and Source declarations in
        // their own nominal profiles and compare every original Eq field.
        let capacity = self.candidate.capacity();
        let cumulative = self.candidate.cumulative();
        let selective_update = self.candidate.selective_update();
        if capacity.total_parameters != actual.capacity.total_parameters
            || capacity.trainable_parameters != actual.capacity.trainable_parameters
            || capacity.maximum_active_parameters != actual.capacity.maximum_active_parameters
            || cumulative.examples_seen != actual.cumulative.examples_seen
            || cumulative.optimizer_steps != actual.cumulative.optimizer_steps
            || cumulative.parameter_updates != actual.cumulative.parameter_updates
            || cumulative.compute_units != actual.cumulative.compute_units
            || cumulative.compute_unit_contract != actual.cumulative.compute_unit_contract
            || selective_update.policy_digest != actual.selective_update.policy_digest
            || selective_update.eligibility_digest != actual.selective_update.eligibility_digest
            || selective_update.schedule_digest != actual.selective_update.schedule_digest
            || selective_update.maximum_parameters_per_step
                != actual.selective_update.maximum_parameters_per_step
        {
            return Err(io::Error::other(
                "declared B candidate budget differs from authenticated native Training work",
            ));
        }
        Ok(())
    }

    pub(super) fn realize(
        &self,
        candidate: StableId,
        fixed_expert: StableId,
        original_training_receipt: Digest32,
    ) -> CellComparisonContractV1 {
        CellComparisonContractV1 {
            candidate: self
                .candidate
                .convert(candidate, original_training_receipt.into_array()),
            fixed_expert: self
                .fixed_expert
                .convert(fixed_expert, self.fixed_training_receipt),
            cost_coverage: CellCostCoverageV1 {
                metering_contract_digest: self.metering_contract,
                required_metrics: self
                    .required_metrics
                    .iter()
                    .map(|metric| match metric {
                        CostMetric::Wall => CellRequiredCostMetricV1::Wall,
                        CostMetric::Cpu => CellRequiredCostMetricV1::Cpu,
                        CostMetric::Energy => CellRequiredCostMetricV1::Energy,
                        CostMetric::StorageRead => CellRequiredCostMetricV1::StorageRead,
                        CostMetric::StorageWrite => CellRequiredCostMetricV1::StorageWrite,
                        CostMetric::StorageRetention => CellRequiredCostMetricV1::StorageRetention,
                        CostMetric::Communication => CellRequiredCostMetricV1::Communication,
                    })
                    .collect(),
            },
        }
    }
}

impl ArmData {
    fn capacity(&self) -> CellParameterCapacityV1 {
        CellParameterCapacityV1 {
            total_parameters: self.total_parameters,
            trainable_parameters: self.trainable_parameters,
            maximum_active_parameters: self.maximum_active_parameters,
        }
    }

    fn cumulative(&self) -> CellTrainingBudgetV1 {
        CellTrainingBudgetV1 {
            examples_seen: self.examples_seen,
            optimizer_steps: self.optimizer_steps,
            parameter_updates: self.parameter_updates,
            compute_units: self.compute_units,
            compute_unit_contract: self.compute_unit_contract,
        }
    }

    fn selective_update(&self) -> CellSelectiveUpdateV1 {
        CellSelectiveUpdateV1 {
            policy_digest: self.update_policy,
            eligibility_digest: self.update_eligibility,
            schedule_digest: self.update_schedule,
            maximum_parameters_per_step: self.maximum_parameters_per_step,
        }
    }

    fn convert(
        &self,
        participant_id: StableId,
        training_receipt_digest: [u8; 32],
    ) -> CellTrainingObservationV1 {
        CellTrainingObservationV1 {
            participant_id,
            capacity: self.capacity(),
            cumulative: self.cumulative(),
            selective_update: self.selective_update(),
            structure_before: self.structure_before,
            structure_after: self.structure_after,
            training_receipt_digest,
        }
    }
}

#[cfg(test)]
#[path = "authority_host_q24_evaluation_comparison_profile_tests.rs"]
mod profile_tests;
