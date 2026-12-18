use super::*;
use codex_hepta_types::StableId;

fn point(name: &str, x: i64, y: i64) -> SensorPointV1 {
    SensorPointV1 {
        point_id: StableId::new(name).unwrap(),
        coordinates: vec![FixedQ32::from_raw(x), FixedQ32::from_raw(y)],
    }
}

#[test]
fn duplicate_coordinates_fail_before_quadratic_selection() {
    let design = SensorCoreDesignV1 {
        sensor_core_id: StableId::new("core").unwrap(),
        state_axis_digest: Digest32::of_bytes(b"axis"),
        candidate_design_digest: Digest32::of_bytes(b"design"),
        seed_digest: Digest32::of_bytes(b"seed"),
        requested_count: 2,
        candidates: vec![point("a", /*x*/ 1, /*y*/ 1), point("b", /*x*/ 1, /*y*/ 1)],
    };
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 100,
    )
    .unwrap();
    assert!(matches!(
        build_sensor_core_controlled_v2(design, &control),
        Err(ControlledSensorCoreError::Operator(
            OperatorClosureError::DuplicateSensorCoordinates
        ))
    ));
}

#[test]
fn cancellation_is_observed_during_candidate_scans() {
    let design = SensorCoreDesignV1 {
        sensor_core_id: StableId::new("core").unwrap(),
        state_axis_digest: Digest32::of_bytes(b"axis"),
        candidate_design_digest: Digest32::of_bytes(b"design"),
        seed_digest: Digest32::of_bytes(b"seed"),
        requested_count: 2,
        candidates: vec![
            point("a", /*x*/ 0, /*y*/ 0),
            point("b", FixedQ32::ONE.raw(), /*y*/ 0),
            point("c", /*x*/ 0, FixedQ32::ONE.raw()),
        ],
    };
    let (control, cancellation) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 1_000,
    )
    .unwrap();
    cancellation.cancel();
    assert!(matches!(
        build_sensor_core_controlled_v2(design, &control),
        Err(ControlledSensorCoreError::WorkControl(
            WorkControlError::Cancelled
        ))
    ));
}
fn three_point_design() -> SensorCoreDesignV1 {
    SensorCoreDesignV1 {
        sensor_core_id: StableId::new("bounded-core").unwrap(),
        state_axis_digest: Digest32::of_bytes(b"axis"),
        candidate_design_digest: Digest32::of_bytes(b"declared-design"),
        seed_digest: Digest32::of_bytes(b"seed"),
        requested_count: 2,
        candidates: vec![
            point("a", /*x*/ 0, /*y*/ 0),
            point("b", /*x*/ 7, /*y*/ 0),
            point("c", /*x*/ 1, /*y*/ 1),
        ],
    }
}

#[test]
fn finite_coverage_and_mesh_ratio_round_conservatively() {
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 1_000,
    )
    .unwrap();
    let manifest = build_sensor_core_controlled_v2(three_point_design(), &control).unwrap();
    // The remaining point is sqrt(2) raw units from the selected pair;
    // the separation lower bound is 3, so ceil((2 * 2^32) / 3) is exact.
    assert_eq!(manifest.fill_distance_q32.raw(), 2);
    assert_eq!(manifest.separation_radius_q32.raw(), 3);
    assert_eq!(manifest.mesh_ratio_q32.raw(), 2_863_311_531);
    assert!(!manifest.authority.grants_any());
}

#[test]
fn manifest_binds_unselected_candidate_identity() {
    let mut design = three_point_design();
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 1_000,
    )
    .unwrap();
    let first = build_sensor_core_controlled_v2(design.clone(), &control).unwrap();
    let unselected = design
        .candidates
        .iter_mut()
        .find(|point| {
            !first
                .selected_points
                .iter()
                .any(|selected| selected.point_id == point.point_id)
        })
        .unwrap();
    // Appending x preserves the a/b/c sort position, coordinates and seed.
    unselected.point_id = StableId::new(format!("{}x", unselected.point_id)).unwrap();
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 1_000,
    )
    .unwrap();
    let second = build_sensor_core_controlled_v2(design, &control).unwrap();
    assert_eq!(first.selected_points, second.selected_points);
    assert_eq!(first.hull_digest, second.hull_digest);
    assert_eq!(first.fill_distance_q32, second.fill_distance_q32);
    assert_eq!(first.mesh_ratio_q32, second.mesh_ratio_q32);
    assert_ne!(first.manifest_digest, second.manifest_digest);
}

#[test]
fn short_operation_budget_is_checked_before_scan_work() {
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 1,
    )
    .unwrap();
    assert!(matches!(
        build_sensor_core_controlled_v2(three_point_design(), &control),
        Err(ControlledSensorCoreError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        ))
    ));
}
