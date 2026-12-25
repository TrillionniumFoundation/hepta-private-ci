use super::*;
use crate::cell_composed_q24::OriginalQ24TrainingWorkObservedV1;

fn declaration() -> ComparisonData {
    let arm = || ArmData {
        total_parameters: 101,
        trainable_parameters: 7,
        maximum_active_parameters: 103,
        examples_seen: 11,
        optimizer_steps: 13,
        parameter_updates: 17,
        compute_units: 19,
        compute_unit_contract: [23; 32],
        update_policy: [29; 32],
        update_eligibility: [31; 32],
        update_schedule: [37; 32],
        maximum_parameters_per_step: 41,
        structure_before: [43; 32],
        structure_after: [47; 32],
    };
    ComparisonData {
        candidate: arm(),
        fixed_expert: arm(),
        fixed_training_receipt: [53; 32],
        metering_contract: [59; 32],
        required_metrics: vec![CostMetric::Wall],
    }
}

fn native_work() -> OriginalQ24TrainingWorkObservedV1 {
    OriginalQ24TrainingWorkObservedV1 {
        capacity: crate::CellParameterCapacityV1 {
            total_parameters: 101,
            trainable_parameters: 7,
            maximum_active_parameters: 103,
        },
        cumulative: crate::CellTrainingBudgetV1 {
            examples_seen: 11,
            optimizer_steps: 13,
            parameter_updates: 17,
            compute_units: 19,
            compute_unit_contract: [23; 32],
        },
        selective_update: crate::CellSelectiveUpdateV1 {
            policy_digest: [29; 32],
            eligibility_digest: [31; 32],
            schedule_digest: [37; 32],
            maximum_parameters_per_step: 41,
        },
    }
}

#[test]
fn original_training_comparison_preserves_all_twelve_work_fields() {
    let declared = declaration();
    declared
        .require_original_training_work(&native_work())
        .unwrap();
    for changed_field in 0..12 {
        let mut actual = native_work();
        match changed_field {
            0 => actual.capacity.total_parameters += 1,
            1 => actual.capacity.trainable_parameters += 1,
            2 => actual.capacity.maximum_active_parameters += 1,
            3 => actual.cumulative.examples_seen += 1,
            4 => actual.cumulative.optimizer_steps += 1,
            5 => actual.cumulative.parameter_updates += 1,
            6 => actual.cumulative.compute_units += 1,
            7 => actual.cumulative.compute_unit_contract[0] ^= 1,
            8 => actual.selective_update.policy_digest[0] ^= 1,
            9 => actual.selective_update.eligibility_digest[0] ^= 1,
            10 => actual.selective_update.schedule_digest[0] ^= 1,
            11 => actual.selective_update.maximum_parameters_per_step += 1,
            _ => unreachable!(),
        }
        let error = declared
            .require_original_training_work(&actual)
            .expect_err("each original Eq field remains binding");
        assert_eq!(error.kind(), io::ErrorKind::Other);
        assert_eq!(
            error.to_string(),
            "declared B candidate budget differs from authenticated native Training work",
            "field {changed_field}",
        );
    }
}
