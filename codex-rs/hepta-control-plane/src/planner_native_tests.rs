use super::super::*;
use super::*;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

#[path = "planner_native_test_support.rs"]
mod support;
use support::*;

mod original {
    use super::*;
    include!("../../../hia/tests/fixtures/control_prepare_plan/original_validation_helpers.rs.txt");
    pub(super) fn prepare(
        snapshot: &GlobalStateSnapshotV1,
        mut request: PlanningRequestV1,
    ) -> Result<PreparedPlanInputV1, PlannerError> {
        include!(
            "../../../hia/tests/fixtures/control_prepare_plan/original_prepare_expression.rs.txt"
        )
    }
}

fn compare(snapshot: &GlobalStateSnapshotV1, request: PlanningRequestV1) {
    let before = snapshot.clone();
    let expected = original::prepare(snapshot, request.clone());
    assert_eq!(super::super::prepare_plan(snapshot, request), expected);
    assert_eq!(snapshot, &before);
}

#[test]
fn native_complete_objects_equal_frozen_original_across_original_limits() {
    for owners in [0, 1, 32] {
        let snapshot = snapshot(owners);
        for axes in [1, 7, 32] {
            for count in [1, 2, 17, 128] {
                let mut request = request(count, axes, owners);
                for candidate in &mut request.candidates {
                    if candidate.candidate_id.as_str() != "abstain" {
                        candidate.final_payload_digests = (0..64)
                            .rev()
                            .map(|index| digest(&format!("payload-{index:02}")))
                            .collect();
                    }
                }
                compare(&snapshot, request);
            }
        }
    }
}

#[test]
fn native_complete_errors_equal_original_at_limits_and_numeric_extrema() {
    let snapshot = snapshot(2);
    let base = request(3, 2, 2);
    let mut cases = Vec::new();
    let mut add = |edit: fn(&mut PlanningRequestV1)| {
        let mut value = base.clone();
        edit(&mut value);
        cases.push(value);
    };
    add(|value| value.evaluation_policy_digest = Digest32::ZERO);
    add(|value| value.resource_profile_digest = Digest32::ZERO);
    add(|value| value.deadline_micros = value.now_micros);
    add(|value| value.candidates.clear());
    add(|value| value.candidates = vec![value.candidates[0].clone(); 129]);
    add(|value| value.resource_reservations.clear());
    add(|value| value.resource_reservations = vec![value.resource_reservations[0].clone(); 33]);
    add(|value| value.candidates[0].plan_digest = Digest32::ZERO);
    add(|value| value.candidates.push(value.candidates[0].clone()));
    add(|value| value.candidates[0].required_owner_ids = vec![id("owner-00"); 33]);
    add(|value| value.candidates[0].final_payload_digests = vec![digest("payload"); 65]);
    add(|value| {
        value.candidates[0].resource_costs = vec![value.candidates[0].resource_costs[0].clone(); 33]
    });
    add(|value| {
        value.candidates[2].final_payload_digests = vec![digest("forbidden-abstain-payload")]
    });
    add(|value| value.candidates[0].final_payload_digests = vec![Digest32::ZERO]);
    add(|value| value.candidates[0].required_owner_ids = vec![id("owner-00"); 2]);
    add(|value| value.candidates[0].final_payload_digests = vec![digest("duplicate"); 2]);
    add(|value| {
        let extra = value.candidates[0].resource_costs[0].clone();
        value.candidates[0].resource_costs.push(extra);
    });
    add(|value| value.candidates[0].resource_costs[0].value = FixedQ32::from_raw(i64::MIN));
    add(|value| value.candidates[0].required_owner_ids = vec![id("unknown-owner")]);
    add(|value| {
        value
            .resource_reservations
            .push(value.resource_reservations[0].clone())
    });
    add(|value| value.resource_reservations[0].endowment = FixedQ32::from_raw(-1));
    add(|value| value.resource_reservations[0].essential_floor = FixedQ32::from_raw(i64::MIN));
    add(|value| {
        value.resource_reservations[0].essential_floor = FixedQ32::from_raw(2);
        value.resource_reservations[0].endowment = FixedQ32::from_raw(1);
    });
    add(|value| {
        value.candidates[0].resource_costs.pop();
    });
    add(|value| {
        value.candidates[0].resource_costs.push(PlannerAxisValueV1 {
            axis: id("zz-unknown"),
            value: FixedQ32::ZERO,
        })
    });
    add(|value| {
        value.candidates.pop();
    });
    add(|value| {
        for reservation in &mut value.resource_reservations {
            reservation.endowment = FixedQ32::from_raw(i64::MAX);
            reservation.essential_floor = FixedQ32::from_raw(i64::MAX);
        }
        value.candidates[2].resource_costs[0].value = FixedQ32::from_raw(1);
    });
    add(|value| value.candidates[0].resource_costs[0].value = FixedQ32::from_raw(i64::MAX));
    add(|value| value.now_micros = u64::MAX);
    for case in cases {
        compare(&snapshot, case);
    }
}

#[test]
fn native_original_first_error_and_snapshot_authentication_are_preserved() {
    let snapshot = snapshot(2);
    let mut value = request(3, 2, 2);
    value.evaluation_policy_digest = Digest32::ZERO;
    value.resource_profile_digest = Digest32::ZERO;
    value.deadline_micros = 0;
    compare(&snapshot, value);
    let mut value = request(3, 2, 2);
    value.candidates[0].plan_digest = Digest32::ZERO;
    value.candidates[0].required_owner_ids = vec![id("owner-00"); 33];
    value.resource_reservations.clear();
    compare(&snapshot, value);
    let mut value = request(3, 2, 2);
    value.candidates[0].required_owner_ids = vec![id("owner-00"); 2];
    value.candidates[0].final_payload_digests = vec![Digest32::ZERO];
    compare(&snapshot, value);
    let mut value = request(3, 2, 2);
    value.candidates[0].resource_costs[0].value = FixedQ32::from_raw(-1);
    let extra = value.candidates[0].resource_costs[0].clone();
    value.candidates[0].resource_costs.push(extra);
    compare(&snapshot, value);
    let mut changed = snapshot.clone();
    changed.snapshot_digest = Digest32::ZERO;
    compare(&changed, request(3, 2, 2));
    let mut changed = snapshot;
    changed.unavailable_owner_ids.push(id("owner-00"));
    changed.snapshot_digest = digest_snapshot(&changed);
    compare(&changed, request(3, 2, 2));
}

fn write_word(bytes: &mut [u8], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn native_prefix_reply_rejects_echo_count_expiry_and_permutation_mutations() {
    let snapshot = snapshot(1);
    let request = request(3, 1, 1);
    let source = codec::prefix(&snapshot, &request);
    let output = must(codec::invoke(&source));
    assert!(matches!(
        prefix::decode(&snapshot, &request, &source, &output),
        Ok(Ok(_))
    ));
    for (offset, replacement) in [
        (40, 2),
        (48, 0),
        (64 + 16, 99),
        (64 + codec::INPUT[0], 1),
        (64 + codec::INPUT[0] + 3 * 8, 1),
    ] {
        let mut changed = output.clone();
        write_word(&mut changed, offset, replacement);
        assert!(prefix::decode(&snapshot, &request, &source, &changed).is_err());
    }
    let mut invalid = request;
    invalid.evaluation_policy_digest = Digest32::ZERO;
    invalid.resource_profile_digest = Digest32::ZERO;
    let source = codec::prefix(&snapshot, &invalid);
    let mut output = must(codec::invoke(&source));
    assert_eq!(codec::word(&output, 16), 1);
    write_word(&mut output, 16, 2);
    assert!(prefix::decode(&snapshot, &invalid, &source, &output).is_err());
}

#[test]
fn native_candidate_reply_rejects_coordinated_error_and_permutation_mutations() {
    let snapshot = snapshot(2);
    let candidate = candidate("work", 2, 2, 1);
    let source = codec::candidate(&snapshot, &candidate, 0, None);
    let output = must(codec::invoke(&source));
    assert!(matches!(
        candidate::decode(&snapshot, &candidate, None, &source, &output),
        Ok(Ok(_))
    ));
    for (offset, replacement) in [
        (16, 13),
        (24, 1),
        (64 + codec::INPUT[1], 1),
        (64 + codec::INPUT[1] + 768, 1),
    ] {
        let mut changed = output.clone();
        write_word(&mut changed, offset, replacement);
        assert!(candidate::decode(&snapshot, &candidate, None, &source, &changed).is_err());
    }
    let mut invalid = candidate;
    invalid.plan_digest = Digest32::ZERO;
    let previous = invalid.candidate_id.clone();
    let source = codec::candidate(&snapshot, &invalid, 1, Some(&previous));
    let mut output = must(codec::invoke(&source));
    assert_eq!(codec::word(&output, 16), 6);
    write_word(&mut output, 16, 7);
    assert!(candidate::decode(&snapshot, &invalid, Some(&previous), &source, &output).is_err());
}

#[test]
fn native_reservation_reply_rejects_fabricated_arithmetic_and_wrong_available_values() {
    let request = request(1, 2, 0);
    let source = codec::reservations(&request.resource_reservations);
    let output = must(codec::invoke(&source));
    assert!(matches!(
        reservations::decode(&request.resource_reservations, &source, &output),
        Ok(Ok(_))
    ));
    for (offset, replacement) in [
        (16, 20),
        (40, 1),
        (48, 1),
        (64 + codec::INPUT[2] + 256, 0),
        (64 + codec::INPUT[2] + 256, 1_u64 << 63),
    ] {
        let mut changed = output.clone();
        write_word(&mut changed, offset, replacement);
        assert!(reservations::decode(&request.resource_reservations, &source, &changed).is_err());
    }
}

fn resource_inputs() -> (Vec<PlanCandidateV1>, Vec<(StableId, FixedQ32)>) {
    let mut candidates = vec![candidate("abstain", 1, 0, 0), candidate("work", 1, 0, 2)];
    for candidate in &mut candidates {
        candidate.resource_costs.reverse();
    }
    (candidates, vec![(id("axis-00"), FixedQ32::from_raw(1))])
}

#[test]
fn native_resource_reply_rejects_coordinated_overbudget_acceptance() {
    let (candidates, available) = resource_inputs();
    let source = codec::feasibility(&candidates, &available);
    let output = must(codec::invoke(&source));
    assert_eq!(
        must(must(resources::decode(
            &candidates,
            &available,
            &source,
            &output
        ))),
        vec![true, false]
    );
    let body = 64 + codec::INPUT[3];
    let mut changed = output.clone();
    write_word(&mut changed, body + 8, 1);
    write_word(&mut changed, body + 1_024 + 8, 0);
    write_word(&mut changed, 48, 2);
    assert!(resources::decode(&candidates, &available, &source, &changed).is_err());
    let mut changed = output.clone();
    write_word(&mut changed, body + 2_048 + 256, 0);
    assert!(resources::decode(&candidates, &available, &source, &changed).is_err());
    let mut changed = output;
    write_word(&mut changed, 16, 21);
    write_word(&mut changed, 24, 1);
    write_word(&mut changed, 32, 0);
    write_word(&mut changed, 40, 1);
    write_word(&mut changed, body + 8, 0);
    write_word(&mut changed, body + 1_024 + 8, 0);
    assert!(resources::decode(&candidates, &available, &source, &changed).is_err());
}

#[test]
fn native_resource_error_witnesses_preserve_missing_before_unknown_and_abstain() {
    let (mut candidates, available) = resource_inputs();
    candidates[0].resource_costs[0].axis = id("zz-unknown");
    let source = codec::feasibility(&candidates, &available);
    let mut output = must(codec::invoke(&source));
    assert_eq!(codec::word(&output, 16), 21);
    write_word(&mut output, 16, 22);
    assert!(resources::decode(&candidates, &available, &source, &output).is_err());
    let (mut candidates, available) = resource_inputs();
    candidates[0].resource_costs[0].value = FixedQ32::from_raw(2);
    let source = codec::feasibility(&candidates, &available);
    let mut output = must(codec::invoke(&source));
    assert_eq!(codec::word(&output, 16), 23);
    write_word(&mut output, 16, 0);
    assert!(resources::decode(&candidates, &available, &source, &output).is_err());
}
