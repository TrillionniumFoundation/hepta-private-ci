use super::*;

#[test]
fn signed_half_tick_profiles_keep_their_original_rounding() {
    let half = FixedQ32::from_raw(1_i64 << 31);
    for (input, legacy, current) in [
        (1, 1, 0),
        (3, 2, 2),
        (5, 3, 2),
        (-1, -1, 0),
        (-3, -2, -2),
        (-5, -3, -2),
    ] {
        assert_eq!(
            mul_q32(half, FixedQ32::from_raw(input)).unwrap().raw(),
            legacy
        );
        assert_eq!(
            crate::mul_q32(half, FixedQ32::from_raw(input))
                .unwrap()
                .raw(),
            current
        );
    }
}

#[test]
fn historical_floor_geometry_keeps_a_distinct_manifest_from_current_coverage() {
    let point = |name: &str, x, y| SensorPointV1 {
        point_id: StableId::new(name).unwrap(),
        coordinates: vec![FixedQ32::from_raw(x), FixedQ32::from_raw(y)],
    };
    let design = SensorCoreDesignV1 {
        sensor_core_id: StableId::new("bounded-core").unwrap(),
        state_axis_digest: Digest32::of_bytes(b"axis"),
        candidate_design_digest: Digest32::of_bytes(b"declared-design"),
        seed_digest: Digest32::from_array({
            let mut bytes = [0; 32];
            bytes[31] = 1;
            bytes
        }),
        requested_count: 2,
        candidates: vec![point("a", 0, 0), point("b", 7, 0), point("c", 1, 1)],
    };
    let current_design = crate::SensorCoreDesignV1 {
        sensor_core_id: design.sensor_core_id.clone(),
        state_axis_digest: design.state_axis_digest,
        candidate_design_digest: design.candidate_design_digest,
        seed_digest: design.seed_digest,
        requested_count: design.requested_count,
        candidates: design
            .candidates
            .iter()
            .map(|point| crate::SensorPointV1 {
                point_id: point.point_id.clone(),
                coordinates: point.coordinates.clone(),
            })
            .collect(),
    };
    let (control, _) = WorkControlV1::new(1_000, 1_000).unwrap();
    let historical = build_sensor_core_controlled_v2(design, &control).unwrap();
    let (current_control, _) = crate::WorkControlV1::new(1_000, 1_000).unwrap();
    let current = crate::build_sensor_core_controlled_v2(current_design, &current_control).unwrap();
    let historical_points = historical
        .selected_points
        .iter()
        .map(|point| (&point.point_id, &point.coordinates))
        .collect::<Vec<_>>();
    let current_points = current
        .selected_points
        .iter()
        .map(|point| (&point.point_id, &point.coordinates))
        .collect::<Vec<_>>();
    assert_eq!(historical_points, current_points);
    assert_eq!(historical.fill_distance_q32.raw(), 1);
    assert_eq!(historical.separation_radius_q32.raw(), 3);
    assert_eq!(historical.mesh_ratio_q32.raw(), 1_431_655_765);
    assert_eq!(current.fill_distance_q32.raw(), 2);
    assert_eq!(current.mesh_ratio_q32.raw(), 2_863_311_531);
    assert_ne!(historical.manifest_digest, current.manifest_digest);
    assert!(!historical.authority.grants_any());
    assert!(!current.authority.grants_any());
}
