//! Controlled farthest-point geometry over a finite candidate design.
//! Coverage and mesh ratio round upward; complete candidate bytes bind the pin.

use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use crate::OperatorClosureError;
use crate::OperatorSensorCoreManifestV1;
use crate::SensorCoreDesignV1;
use crate::SensorPointV1;
use crate::WorkControlError;
use crate::WorkControlV1;

const MAX_DESIGN_POINTS: usize = 16_384;
const MAX_DIMENSIONS: usize = 32;
const MAX_SENSORS: usize = 4_096;
const CHECKPOINT_INTERVAL: u64 = 512;

/// Controlled deterministic farthest-point construction for qualification-scale
/// sensor cores. Coordinate uniqueness is O(n log n), and all large scans are
/// bounded by the supplied work capability.
pub fn build_sensor_core_controlled_v2(
    mut design: SensorCoreDesignV1,
    control: &WorkControlV1,
) -> Result<OperatorSensorCoreManifestV1, ControlledSensorCoreError> {
    control.checkpoint(/*completed_operations*/ 0)?;
    for digest in [
        design.state_axis_digest,
        design.candidate_design_digest,
        design.seed_digest,
    ] {
        if digest.is_zero() {
            return Err(OperatorClosureError::EmptyDigest("sensor-core identity").into());
        }
    }
    if design.candidates.len() < 2
        || design.candidates.len() > MAX_DESIGN_POINTS
        || design.requested_count < 2
        || design.requested_count > MAX_SENSORS
        || design.requested_count > design.candidates.len()
    {
        return Err(OperatorClosureError::SensorCount.into());
    }
    design
        .candidates
        .sort_by(|left, right| left.point_id.cmp(&right.point_id));
    if let Some(adjacent) = design
        .candidates
        .windows(2)
        .find(|adjacent| adjacent[0].point_id == adjacent[1].point_id)
    {
        return Err(
            OperatorClosureError::DuplicateSensorId(adjacent[0].point_id.to_string()).into(),
        );
    }
    let dimensions = design.candidates[0].coordinates.len();
    if !(1..=MAX_DIMENSIONS).contains(&dimensions) {
        return Err(OperatorClosureError::SensorDimension.into());
    }

    let mut operations = 0_u64;
    let mut coordinate_keys = BTreeSet::new();
    for candidate in &design.candidates {
        checkpoint_increment(control, &mut operations)?;
        if candidate.coordinates.len() != dimensions
            || candidate
                .coordinates
                .iter()
                .any(|coordinate| !(FixedQ32::ZERO..=FixedQ32::ONE).contains(coordinate))
        {
            return Err(OperatorClosureError::SensorCoordinate.into());
        }
        let key = candidate
            .coordinates
            .iter()
            .map(|coordinate| coordinate.raw())
            .collect::<Vec<_>>();
        if !coordinate_keys.insert(key) {
            return Err(OperatorClosureError::DuplicateSensorCoordinates.into());
        }
    }

    let seed_bytes: [u8; 8] = design.seed_digest.as_array()[..8]
        .try_into()
        .map_err(|_| OperatorClosureError::InternalInvariant)?;
    let candidate_count =
        u64::try_from(design.candidates.len()).map_err(|_| OperatorClosureError::Arithmetic)?;
    let first_index = usize::try_from(u64::from_be_bytes(seed_bytes) % candidate_count)
        .map_err(|_| OperatorClosureError::Arithmetic)?;
    let mut selected_flags = vec![false; design.candidates.len()];
    let mut selected_indices = vec![first_index];
    selected_flags[first_index] = true;
    let mut nearest_squared = Vec::with_capacity(design.candidates.len());
    for candidate in &design.candidates {
        checkpoint_increment(control, &mut operations)?;
        nearest_squared.push(distance_squared(
            candidate,
            &design.candidates[first_index],
        )?);
    }

    while selected_indices.len() < design.requested_count {
        control.checkpoint(operations)?;
        let mut best: Option<(usize, u128)> = None;
        for (index, distance) in nearest_squared.iter().copied().enumerate() {
            checkpoint_increment(control, &mut operations)?;
            if selected_flags[index] {
                continue;
            }
            if best.is_none_or(|(_, best_distance)| distance > best_distance) {
                best = Some((index, distance));
            }
        }
        let Some((selected_index, _)) = best else {
            return Err(OperatorClosureError::InternalInvariant.into());
        };
        selected_flags[selected_index] = true;
        selected_indices.push(selected_index);
        for (index, candidate) in design.candidates.iter().enumerate() {
            checkpoint_increment(control, &mut operations)?;
            if selected_flags[index] {
                nearest_squared[index] = 0;
                continue;
            }
            let distance = distance_squared(candidate, &design.candidates[selected_index])?;
            nearest_squared[index] = nearest_squared[index].min(distance);
        }
    }

    let mut selected_points = Vec::with_capacity(selected_indices.len());
    for index in selected_indices {
        checkpoint_increment(control, &mut operations)?;
        selected_points.push(design.candidates[index].clone());
    }
    let mut fill_distance_squared = 0_u128;
    for distance in nearest_squared {
        checkpoint_increment(control, &mut operations)?;
        fill_distance_squared = fill_distance_squared.max(distance);
    }
    let mut fill_distance_raw = integer_sqrt(fill_distance_squared)?;
    if fill_distance_raw * fill_distance_raw < fill_distance_squared {
        fill_distance_raw += 1;
    }
    let mut minimum_separation_squared = u128::MAX;
    for left in 0..selected_points.len() {
        for right in left + 1..selected_points.len() {
            checkpoint_increment(control, &mut operations)?;
            minimum_separation_squared = minimum_separation_squared.min(distance_squared(
                &selected_points[left],
                &selected_points[right],
            )?);
        }
    }
    control.checkpoint(operations)?;
    let separation_radius_raw = integer_sqrt(minimum_separation_squared)? / 2;
    if separation_radius_raw == 0 {
        return Err(OperatorClosureError::SensorSeparation.into());
    }
    let mesh_ratio_raw = fill_distance_raw
        .checked_shl(32)
        .ok_or(OperatorClosureError::Arithmetic)?
        .div_ceil(separation_radius_raw);
    let fill_distance_q32 = fixed_from_u128(fill_distance_raw)?;
    let separation_radius_q32 = fixed_from_u128(separation_radius_raw)?;
    let mesh_ratio_q32 = fixed_from_u128(mesh_ratio_raw)?;
    if mesh_ratio_q32.raw() > 4 * FixedQ32::ONE.raw() {
        return Err(OperatorClosureError::MeshRatio.into());
    }

    let hull_digest = digest_sensor_points(
        b"hepta.bellman-operator.sensor-hull.v2",
        &selected_points,
        control,
        &mut operations,
    )?;
    let design_digest = digest_sensor_points(
        b"hepta.bellman-operator.sensor-design.v1",
        &design.candidates,
        control,
        &mut operations,
    )?;
    // This domain distinguishes seeded, conservatively rounded candidates from
    // both historical V2 constructions. Old manifests require reconstruction.
    let mut bytes = b"hepta.bellman-operator.sensor-core.controlled.v3".to_vec();
    push_id(&mut bytes, design.sensor_core_id.as_str())?;
    bytes.extend_from_slice(design.state_axis_digest.as_array());
    bytes.extend_from_slice(design.candidate_design_digest.as_array());
    bytes.extend_from_slice(design.seed_digest.as_array());
    bytes.extend_from_slice(design_digest.as_array());
    bytes.extend_from_slice(
        &u32::try_from(selected_points.len())
            .map_err(|_| OperatorClosureError::Arithmetic)?
            .to_be_bytes(),
    );
    for point in &selected_points {
        checkpoint_increment(control, &mut operations)?;
        push_sensor_point(&mut bytes, point)?;
    }
    for value in [fill_distance_q32, separation_radius_q32, mesh_ratio_q32] {
        bytes.extend_from_slice(&value.raw().to_be_bytes());
    }
    bytes.extend_from_slice(hull_digest.as_array());
    let manifest_digest = Digest32::of_bytes(&bytes);
    control.checkpoint(operations)?;
    Ok(OperatorSensorCoreManifestV1 {
        sensor_core_id: design.sensor_core_id,
        state_axis_digest: design.state_axis_digest,
        candidate_design_digest: design.candidate_design_digest,
        seed_digest: design.seed_digest,
        selected_points,
        fill_distance_q32,
        separation_radius_q32,
        mesh_ratio_q32,
        hull_digest,
        manifest_digest,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ControlledSensorCoreError {
    Operator(OperatorClosureError),
    WorkControl(WorkControlError),
}

impl fmt::Display for ControlledSensorCoreError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for ControlledSensorCoreError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Operator(error) => Some(error),
            Self::WorkControl(error) => Some(error),
        }
    }
}

impl From<OperatorClosureError> for ControlledSensorCoreError {
    fn from(value: OperatorClosureError) -> Self {
        Self::Operator(value)
    }
}

impl From<WorkControlError> for ControlledSensorCoreError {
    fn from(value: WorkControlError) -> Self {
        Self::WorkControl(value)
    }
}

fn checkpoint_increment(
    control: &WorkControlV1,
    operations: &mut u64,
) -> Result<(), ControlledSensorCoreError> {
    *operations = operations
        .checked_add(1)
        .ok_or(OperatorClosureError::Arithmetic)?;
    if *operations > control.max_operations() || (*operations).is_multiple_of(CHECKPOINT_INTERVAL) {
        control.checkpoint(*operations)?;
    }
    Ok(())
}

fn distance_squared(
    left: &SensorPointV1,
    right: &SensorPointV1,
) -> Result<u128, OperatorClosureError> {
    if left.coordinates.len() != right.coordinates.len() {
        return Err(OperatorClosureError::SensorDimension);
    }
    left.coordinates
        .iter()
        .zip(&right.coordinates)
        .try_fold(0_u128, |sum, (left, right)| {
            let delta = i128::from(left.raw()) - i128::from(right.raw());
            let magnitude = delta.unsigned_abs();
            sum.checked_add(
                magnitude
                    .checked_mul(magnitude)
                    .ok_or(OperatorClosureError::Arithmetic)?,
            )
            .ok_or(OperatorClosureError::Arithmetic)
        })
}

fn integer_sqrt(value: u128) -> Result<u128, OperatorClosureError> {
    if value == u128::MAX {
        return Err(OperatorClosureError::InternalInvariant);
    }
    Ok(value.isqrt())
}

fn fixed_from_u128(value: u128) -> Result<FixedQ32, OperatorClosureError> {
    Ok(FixedQ32::from_raw(
        i64::try_from(value).map_err(|_| OperatorClosureError::Arithmetic)?,
    ))
}

fn digest_sensor_points(
    domain: &[u8],
    points: &[SensorPointV1],
    control: &WorkControlV1,
    operations: &mut u64,
) -> Result<Digest32, ControlledSensorCoreError> {
    let mut bytes = domain.to_vec();
    bytes.extend_from_slice(
        &u32::try_from(points.len())
            .map_err(|_| OperatorClosureError::Arithmetic)?
            .to_be_bytes(),
    );
    for point in points {
        checkpoint_increment(control, operations)?;
        push_sensor_point(&mut bytes, point)?;
    }
    Ok(Digest32::of_bytes(&bytes))
}

fn push_sensor_point(
    bytes: &mut Vec<u8>,
    point: &SensorPointV1,
) -> Result<(), OperatorClosureError> {
    push_id(bytes, point.point_id.as_str())?;
    bytes.extend_from_slice(
        &u32::try_from(point.coordinates.len())
            .map_err(|_| OperatorClosureError::Arithmetic)?
            .to_be_bytes(),
    );
    for coordinate in &point.coordinates {
        bytes.extend_from_slice(&coordinate.raw().to_be_bytes());
    }
    Ok(())
}

fn push_id(bytes: &mut Vec<u8>, value: &str) -> Result<(), OperatorClosureError> {
    bytes.extend_from_slice(
        &u32::try_from(value.len())
            .map_err(|_| OperatorClosureError::Arithmetic)?
            .to_be_bytes(),
    );
    bytes.extend_from_slice(value.as_bytes());
    Ok(())
}

#[cfg(test)]
mod tests {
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
}
