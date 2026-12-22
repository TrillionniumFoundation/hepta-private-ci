//! Public, behavior-oriented qualification receipt for bounded sensor-core builds.
//!
//! The receipt exposes the executed algorithm mode and validates geometry against
//! the complete input design, not only the reduced working set. Private refactors
//! therefore cannot invalidate the contract while omission of a cluster or
//! outlier cannot produce a misleadingly small working-set fill distance.

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use crate::authoritative::OperatorResourceKindV1;
use crate::authoritative::OperatorSensorCoreBuildReceiptV2;
use crate::authoritative::OperatorWorkErrorV1;
use crate::authoritative::OperatorWorkMeter;
use crate::authoritative::OperatorWorkSnapshotV1;
use crate::authoritative::SensorCoreBuildErrorV2;
use crate::authoritative::SensorCoreDesignV1;
use crate::authoritative::SensorCoreExecutionProfileV2;
use crate::authoritative::SensorPointV1;
use crate::authoritative::budget::with_inherited_fit_context_v1;
use crate::authoritative::build_sensor_core_v2;
use crate::authoritative::checked_add;
use crate::authoritative::checked_mul;
use crate::authoritative::checked_u64;
use crate::authoritative::sensor_core_v2::estimate_sensor_build_bytes;
use crate::authoritative::sensor_core_v2::sensor_core_work_bound;
use crate::authoritative::sensor_core_v2::validate_sensor_core_input;
use crate::authoritative::sort_work;

const REDUCTION_ALGORITHM_ID_V1: &[u8] =
    b"hepta.learning.operator.sensor-core.fingerprint-stratified-fps.v1";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SensorCoreSelectionModeV1 {
    Exact,
    DeterministicallyReduced,
}

impl SensorCoreSelectionModeV1 {
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Exact => "exact",
            Self::DeterministicallyReduced => "reduced",
        }
    }

    const fn tag(self) -> u8 {
        match self {
            Self::Exact => 0,
            Self::DeterministicallyReduced => 1,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct QualifiedSensorCoreBuildReceiptV1 {
    pub build: OperatorSensorCoreBuildReceiptV2,
    pub selection_mode: SensorCoreSelectionModeV1,
    /// Canonical digest of every submitted point ID and coordinate.
    pub full_input_candidate_digest: Digest32,
    pub reduction_algorithm_digest: Digest32,
    /// Algorithm identity plus exact/working candidate limits.
    pub reduction_profile_digest: Digest32,
    /// Covering radius measured over every submitted candidate.
    pub full_input_fill_distance_q32: FixedQ32,
    /// Full-input fill distance divided by selected-point separation radius.
    pub full_input_mesh_ratio_q32: FixedQ32,
    /// Aggregate build plus full-input geometry-validation work.
    pub total_work: OperatorWorkSnapshotV1,
    pub qualification_receipt_digest: Digest32,
}

/// Build a bounded sensor core and emit a semantic qualification receipt.
///
/// `selection_mode` is derived from the executed path, not caller input. The
/// complete input set, algorithm identity, working-set limits, full-input
/// geometry and total work are digest-bound. Qualification consumes this public
/// behavior instead of inspecting private source symbols.
pub fn build_sensor_core_qualified_v1(
    design: SensorCoreDesignV1,
    profile: SensorCoreExecutionProfileV2,
) -> Result<QualifiedSensorCoreBuildReceiptV1, SensorCoreBuildErrorV2> {
    with_inherited_fit_context_v1(move || build_sensor_core_qualified_inner(design, profile))
}

fn build_sensor_core_qualified_inner(
    design: SensorCoreDesignV1,
    profile: SensorCoreExecutionProfileV2,
) -> Result<QualifiedSensorCoreBuildReceiptV1, SensorCoreBuildErrorV2> {
    let dimensions = validate_sensor_core_input(&design, profile)?;
    let n = checked_u64(design.candidates.len())?;
    let d = checked_u64(dimensions)?;
    let coordinate_count = checked_mul(n, d)?;
    let preparation_work = checked_add(sort_work(design.candidates.len())?, coordinate_count)?;
    let geometry_work_bound = checked_mul(coordinate_count, checked_u64(design.requested_count)?)?;
    let mut meter = OperatorWorkMeter::new(profile.budget)?;
    meter.preflight_operations(checked_add(
        sensor_core_work_bound(&design, profile, dimensions)?,
        checked_add(preparation_work, geometry_work_bound)?,
    )?)?;
    let mut id_bytes = 0;
    for point in &design.candidates {
        id_bytes = checked_add(id_bytes, checked_u64(point.point_id.as_str().len())?)?;
    }
    let canonical_bytes = checked_add(
        id_bytes,
        checked_mul(n, checked_add(8, checked_mul(d, 8)?)?)?,
    )?;
    // The complete cloned input remains live during both reduced construction
    // and full-input validation. Its reservation must not disappear between
    // these stages, and it coexists with the builder's own working allocation.
    let wrapper_bytes = checked_add(
        checked_add(
            checked_mul(
                n,
                u64::try_from(2 * std::mem::size_of::<SensorPointV1>())
                    .map_err(|_| SensorCoreBuildErrorV2::Arithmetic)?,
            )?,
            checked_add(checked_mul(coordinate_count, 8)?, id_bytes)?,
        )?,
        checked_add(checked_mul(canonical_bytes, 2)?, 1_024)?,
    )?;
    let aggregate_bytes = checked_add(
        wrapper_bytes,
        estimate_sensor_build_bytes(&design, dimensions)?,
    )?;
    if aggregate_bytes > profile.budget.max_estimated_bytes {
        return Err(SensorCoreBuildErrorV2::Work(
            OperatorWorkErrorV1::ResourceExhausted {
                resource: OperatorResourceKindV1::EstimatedBytes,
                required: aggregate_bytes,
                limit: profile.budget.max_estimated_bytes,
            },
        ));
    }
    meter.reserve_total_bytes(wrapper_bytes)?;
    let mut all_candidates = design.candidates.clone();
    all_candidates.sort_by_key(|point| point.point_id.clone());
    meter.consume(sort_work(all_candidates.len())?)?;
    let full_input_candidate_digest = digest_candidate_set(&all_candidates)?;
    meter.consume(coordinate_count)?;
    let build = build_sensor_core_v2(design, profile)?;
    let selection_mode = if build.approximation_applied {
        SensorCoreSelectionModeV1::DeterministicallyReduced
    } else {
        SensorCoreSelectionModeV1::Exact
    };
    let reduction_algorithm_digest = Digest32::of_bytes(REDUCTION_ALGORITHM_ID_V1);
    let reduction_profile_digest = digest_reduction_profile(
        reduction_algorithm_digest,
        build.profile.exact_candidate_limit,
        build.profile.maximum_working_candidates,
    )?;
    let (full_input_fill_distance_q32, full_input_mesh_ratio_q32) = validate_full_input_geometry(
        &all_candidates,
        &build.manifest.selected_points,
        build.manifest.separation_radius_q32,
        &mut meter,
    )?;
    if full_input_mesh_ratio_q32.raw() > 4 * FixedQ32::ONE.raw() {
        return Err(SensorCoreBuildErrorV2::MeshRatio);
    }
    let wrapper_work = meter.finish()?;
    let total_work = OperatorWorkSnapshotV1 {
        operations: checked_add(build.work.operations, wrapper_work.operations)?,
        estimated_bytes: checked_add(build.work.estimated_bytes, wrapper_work.estimated_bytes)?,
        // Both meters inherit the same context start, so the later snapshot is
        // the elapsed time of the complete build-plus-validation operation.
        elapsed_micros: build.work.elapsed_micros.max(wrapper_work.elapsed_micros),
    };
    let mut bytes = b"hepta.learning.operator.qualified-sensor-core.v3".to_vec();
    bytes.extend_from_slice(build.receipt_digest.as_array());
    bytes.push(selection_mode.tag());
    bytes.extend_from_slice(full_input_candidate_digest.as_array());
    bytes.extend_from_slice(reduction_algorithm_digest.as_array());
    bytes.extend_from_slice(reduction_profile_digest.as_array());
    bytes.extend_from_slice(&full_input_fill_distance_q32.raw().to_be_bytes());
    bytes.extend_from_slice(&full_input_mesh_ratio_q32.raw().to_be_bytes());
    bytes.extend_from_slice(&total_work.operations.to_be_bytes());
    bytes.extend_from_slice(&total_work.estimated_bytes.to_be_bytes());
    bytes.extend_from_slice(&total_work.elapsed_micros.to_be_bytes());
    let qualification_receipt_digest = Digest32::of_bytes(&bytes);
    Ok(QualifiedSensorCoreBuildReceiptV1 {
        build,
        selection_mode,
        full_input_candidate_digest,
        reduction_algorithm_digest,
        reduction_profile_digest,
        full_input_fill_distance_q32,
        full_input_mesh_ratio_q32,
        total_work,
        qualification_receipt_digest,
    })
}

fn digest_reduction_profile(
    algorithm: Digest32,
    exact_candidate_limit: usize,
    maximum_working_candidates: usize,
) -> Result<Digest32, SensorCoreBuildErrorV2> {
    let mut bytes = b"hepta.learning.operator.sensor-reduction-profile.v1".to_vec();
    bytes.extend_from_slice(algorithm.as_array());
    bytes.extend_from_slice(
        &u64::try_from(exact_candidate_limit)
            .map_err(|_| SensorCoreBuildErrorV2::Arithmetic)?
            .to_be_bytes(),
    );
    bytes.extend_from_slice(
        &u64::try_from(maximum_working_candidates)
            .map_err(|_| SensorCoreBuildErrorV2::Arithmetic)?
            .to_be_bytes(),
    );
    Ok(Digest32::of_bytes(&bytes))
}

fn digest_candidate_set(candidates: &[SensorPointV1]) -> Result<Digest32, SensorCoreBuildErrorV2> {
    let mut bytes = b"hepta.learning.operator.sensor-candidate-set.v1".to_vec();
    bytes.extend_from_slice(
        &u32::try_from(candidates.len())
            .map_err(|_| SensorCoreBuildErrorV2::Arithmetic)?
            .to_be_bytes(),
    );
    for point in candidates {
        let id = point.point_id.as_str().as_bytes();
        bytes.extend_from_slice(
            &u32::try_from(id.len())
                .map_err(|_| SensorCoreBuildErrorV2::Arithmetic)?
                .to_be_bytes(),
        );
        bytes.extend_from_slice(id);
        bytes.extend_from_slice(
            &u32::try_from(point.coordinates.len())
                .map_err(|_| SensorCoreBuildErrorV2::Arithmetic)?
                .to_be_bytes(),
        );
        for coordinate in &point.coordinates {
            bytes.extend_from_slice(&coordinate.raw().to_be_bytes());
        }
    }
    Ok(Digest32::of_bytes(&bytes))
}

fn validate_full_input_geometry(
    candidates: &[SensorPointV1],
    selected: &[SensorPointV1],
    separation_radius_q32: FixedQ32,
    meter: &mut OperatorWorkMeter,
) -> Result<(FixedQ32, FixedQ32), SensorCoreBuildErrorV2> {
    let dimensions = candidates
        .first()
        .ok_or(SensorCoreBuildErrorV2::InternalInvariant)?
        .coordinates
        .len();
    let required = checked_mul(
        checked_mul(checked_u64(candidates.len())?, checked_u64(selected.len())?)?,
        checked_u64(dimensions)?,
    )?;
    meter.preflight_operations(required)?;
    let mut maximum_nearest_squared = 0_u128;
    for candidate in candidates {
        let mut nearest = u128::MAX;
        for sensor in selected {
            nearest = nearest.min(distance_squared(candidate, sensor, meter)?);
        }
        maximum_nearest_squared = maximum_nearest_squared.max(nearest);
    }
    let mut fill_raw = integer_sqrt(maximum_nearest_squared)?;
    if fill_raw * fill_raw < maximum_nearest_squared {
        fill_raw += 1;
    }
    let separation_raw = u128::try_from(separation_radius_q32.raw())
        .map_err(|_| SensorCoreBuildErrorV2::SensorSeparation)?;
    if separation_raw == 0 {
        return Err(SensorCoreBuildErrorV2::SensorSeparation);
    }
    let mesh_raw = fill_raw
        .checked_shl(32)
        .ok_or(SensorCoreBuildErrorV2::Arithmetic)?
        .div_ceil(separation_raw);
    Ok((fixed_from_u128(fill_raw)?, fixed_from_u128(mesh_raw)?))
}

fn distance_squared(
    left: &SensorPointV1,
    right: &SensorPointV1,
    meter: &mut OperatorWorkMeter,
) -> Result<u128, SensorCoreBuildErrorV2> {
    let mut total = 0_u128;
    for (left, right) in left.coordinates.iter().zip(&right.coordinates) {
        meter.consume(1)?;
        let delta = i128::from(left.raw()) - i128::from(right.raw());
        let magnitude = delta.unsigned_abs();
        total = total
            .checked_add(
                magnitude
                    .checked_mul(magnitude)
                    .ok_or(SensorCoreBuildErrorV2::Arithmetic)?,
            )
            .ok_or(SensorCoreBuildErrorV2::Arithmetic)?;
    }
    Ok(total)
}

fn integer_sqrt(value: u128) -> Result<u128, SensorCoreBuildErrorV2> {
    if value < 2 {
        return Ok(value);
    }
    let mut left = 1_u128;
    let mut right = value.min(u128::from(u64::MAX));
    while left <= right {
        let middle = left + (right - left) / 2;
        let quotient = value / middle;
        if middle == quotient {
            return Ok(middle);
        }
        if middle < quotient {
            left = middle
                .checked_add(1)
                .ok_or(SensorCoreBuildErrorV2::Arithmetic)?;
        } else {
            right = middle - 1;
        }
    }
    Ok(right)
}

fn fixed_from_u128(value: u128) -> Result<FixedQ32, SensorCoreBuildErrorV2> {
    let raw = i64::try_from(value).map_err(|_| SensorCoreBuildErrorV2::Arithmetic)?;
    Ok(FixedQ32::from_raw(raw))
}

#[cfg(test)]
mod tests {
    use crate::authoritative::OperatorResourceBudgetV1;
    use codex_hepta_types::StableId;

    use super::*;

    fn id(value: impl Into<String>) -> StableId {
        StableId::new(value.into()).unwrap()
    }

    fn profile(exact_candidate_limit: usize) -> SensorCoreExecutionProfileV2 {
        SensorCoreExecutionProfileV2 {
            budget: OperatorResourceBudgetV1::qualification_default(),
            exact_candidate_limit,
            maximum_working_candidates: exact_candidate_limit,
        }
    }

    fn design(candidate_count: usize) -> SensorCoreDesignV1 {
        let denominator = i64::try_from(candidate_count - 1).unwrap();
        SensorCoreDesignV1 {
            sensor_core_id: id("qualification-mode-core"),
            state_axis_digest: Digest32::of_bytes(b"qualification-mode-axis"),
            candidate_design_digest: Digest32::of_bytes(
                format!("qualification-mode-design-{candidate_count}").as_bytes(),
            ),
            seed_digest: Digest32::of_bytes(b"qualification-mode-seed"),
            requested_count: 4,
            candidates: (0..candidate_count)
                .map(|index| SensorPointV1 {
                    point_id: id(format!("point-{index:04}")),
                    coordinates: vec![FixedQ32::from_raw(
                        i64::try_from(index).unwrap() * FixedQ32::ONE.raw() / denominator,
                    )],
                })
                .collect(),
        }
    }

    fn diagonal_manifold(candidate_count: usize) -> SensorCoreDesignV1 {
        let denominator = i64::try_from(candidate_count - 1).unwrap();
        let mut value = design(candidate_count);
        value.candidate_design_digest = Digest32::of_bytes(b"diagonal-manifold");
        for (index, point) in value.candidates.iter_mut().enumerate() {
            let coordinate = FixedQ32::from_raw(
                i64::try_from(index).unwrap() * FixedQ32::ONE.raw() / denominator,
            );
            point.coordinates = vec![coordinate, coordinate];
        }
        value
    }

    fn clustered_with_outlier() -> SensorCoreDesignV1 {
        let mut value = design(64);
        value.candidate_design_digest = Digest32::of_bytes(b"clustered-outlier");
        for (index, point) in value.candidates.iter_mut().enumerate() {
            let raw = if index == 63 {
                FixedQ32::ONE.raw()
            } else {
                i64::try_from(index).unwrap() * FixedQ32::ONE.raw() / 630
            };
            point.coordinates = vec![FixedQ32::from_raw(raw)];
        }
        value
    }

    #[test]
    fn semantic_receipt_reports_exact_and_reduced_modes() {
        let exact = build_sensor_core_qualified_v1(design(16), profile(16)).unwrap();
        // Omitting one candidate exercises the reduced mode while retaining a
        // deterministic well-conditioned full-input geometry fixture.
        let reduced = build_sensor_core_qualified_v1(design(16), profile(15)).unwrap();
        assert_eq!(exact.selection_mode, SensorCoreSelectionModeV1::Exact);
        assert_eq!(exact.selection_mode.as_str(), "exact");
        assert_eq!(
            reduced.selection_mode,
            SensorCoreSelectionModeV1::DeterministicallyReduced
        );
        assert_eq!(reduced.selection_mode.as_str(), "reduced");
        assert_ne!(
            exact.qualification_receipt_digest,
            reduced.qualification_receipt_digest
        );
        assert_ne!(
            exact.reduction_profile_digest,
            reduced.reduction_profile_digest
        );
        assert_eq!(
            exact.full_input_fill_distance_q32,
            exact.build.manifest.fill_distance_q32
        );
        assert!(reduced.full_input_fill_distance_q32 >= reduced.build.manifest.fill_distance_q32);
    }

    #[test]
    fn full_input_digest_is_order_independent_and_content_sensitive() {
        let left = build_sensor_core_qualified_v1(design(16), profile(16)).unwrap();
        let mut reordered = design(16);
        reordered.candidates.reverse();
        let right = build_sensor_core_qualified_v1(reordered, profile(16)).unwrap();
        assert_eq!(
            left.full_input_candidate_digest,
            right.full_input_candidate_digest
        );
        let mut changed = design(16);
        changed.candidates[3].coordinates[0] =
            FixedQ32::from_raw(changed.candidates[3].coordinates[0].raw() + 1);
        let changed = build_sensor_core_qualified_v1(changed, profile(16)).unwrap();
        assert_ne!(
            left.full_input_candidate_digest,
            changed.full_input_candidate_digest
        );
    }

    #[test]
    fn reduced_mode_is_deterministic_and_fails_closed_on_geometry() {
        let left = build_sensor_core_qualified_v1(design(64), profile(16));
        let right = build_sensor_core_qualified_v1(design(64), profile(16));
        match (left, right) {
            (Ok(receipt), Ok(repeated)) => {
                // Geometry and construction identities are deterministic.
                // Observed elapsed time and its qualification receipt digest
                // intentionally describe the individual execution.
                assert_eq!(
                    (
                        &receipt.build.manifest,
                        receipt.build.receipt_digest,
                        receipt.selection_mode,
                        receipt.full_input_candidate_digest,
                        receipt.reduction_algorithm_digest,
                        receipt.reduction_profile_digest,
                        receipt.full_input_fill_distance_q32,
                        receipt.full_input_mesh_ratio_q32,
                        receipt.total_work.operations,
                        receipt.total_work.estimated_bytes,
                    ),
                    (
                        &repeated.build.manifest,
                        repeated.build.receipt_digest,
                        repeated.selection_mode,
                        repeated.full_input_candidate_digest,
                        repeated.reduction_algorithm_digest,
                        repeated.reduction_profile_digest,
                        repeated.full_input_fill_distance_q32,
                        repeated.full_input_mesh_ratio_q32,
                        repeated.total_work.operations,
                        repeated.total_work.estimated_bytes,
                    ),
                );
                assert_eq!(
                    receipt.selection_mode,
                    SensorCoreSelectionModeV1::DeterministicallyReduced
                );
                assert!(receipt.full_input_mesh_ratio_q32.raw() <= 4 * FixedQ32::ONE.raw());
                assert!(receipt.total_work.operations > receipt.build.work.operations);
            }
            (Err(SensorCoreBuildErrorV2::MeshRatio), Err(SensorCoreBuildErrorV2::MeshRatio)) => {}
            unexpected => panic!("inconsistent reduced geometry result: {unexpected:?}"),
        }
    }

    #[test]
    fn low_dimensional_manifold_is_checked_against_every_input_point() {
        match build_sensor_core_qualified_v1(diagonal_manifold(64), profile(16)) {
            Ok(receipt) => {
                assert_eq!(
                    receipt.selection_mode,
                    SensorCoreSelectionModeV1::DeterministicallyReduced
                );
                assert!(
                    receipt.full_input_fill_distance_q32
                        >= receipt.build.manifest.fill_distance_q32
                );
                assert!(receipt.full_input_mesh_ratio_q32.raw() <= 4 * FixedQ32::ONE.raw());
            }
            Err(SensorCoreBuildErrorV2::MeshRatio) => {}
            Err(error) => panic!("unexpected manifold failure: {error:?}"),
        }
    }

    #[test]
    fn clustered_outlier_cannot_hide_behind_working_set_geometry() {
        match build_sensor_core_qualified_v1(clustered_with_outlier(), profile(16)) {
            Ok(receipt) => {
                assert!(
                    receipt.full_input_fill_distance_q32
                        >= receipt.build.manifest.fill_distance_q32
                );
                assert!(receipt.full_input_mesh_ratio_q32.raw() <= 4 * FixedQ32::ONE.raw());
            }
            Err(SensorCoreBuildErrorV2::MeshRatio) => {}
            Err(error) => panic!("unexpected clustered/outlier failure: {error:?}"),
        }
    }

    #[test]
    fn full_input_geometry_work_is_budgeted() {
        let mut constrained = profile(16);
        constrained.budget.max_operations = 1_000;
        let result = build_sensor_core_qualified_v1(design(64), constrained);
        assert!(matches!(
            result,
            Err(SensorCoreBuildErrorV2::Work(
                OperatorWorkErrorV1::ResourceExhausted {
                    resource: OperatorResourceKindV1::Operations,
                    ..
                }
            ))
        ));
    }

    #[test]
    fn qualified_build_preflights_bytes_before_cloning_and_coordinate_indexing() {
        let mut input = design(16);
        input.candidates[1].coordinates = input.candidates[0].coordinates.clone();
        let mut constrained = profile(16);
        constrained.budget.max_estimated_bytes = 1;
        assert!(matches!(
            build_sensor_core_qualified_v1(input, constrained),
            Err(SensorCoreBuildErrorV2::Work(
                OperatorWorkErrorV1::ResourceExhausted {
                    resource: OperatorResourceKindV1::EstimatedBytes,
                    ..
                }
            ))
        ));
    }

    #[test]
    fn full_input_geometry_rounds_up_and_accounts_for_persistent_candidate_copy() {
        let mut input = design(3);
        input.requested_count = 2;
        for (index, candidate) in input.candidates.iter_mut().enumerate() {
            let raw = FixedQ32::from_raw(i64::try_from(index).unwrap() * 4);
            candidate.coordinates = vec![raw, raw];
        }
        let receipt = build_sensor_core_qualified_v1(input, profile(3)).unwrap();
        assert_eq!(
            (
                receipt.full_input_fill_distance_q32,
                receipt.full_input_mesh_ratio_q32
            ),
            (FixedQ32::from_raw(6), FixedQ32::from_raw(5_153_960_756)),
        );
        assert!(receipt.total_work.estimated_bytes > receipt.build.work.estimated_bytes);
    }
}
