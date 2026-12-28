use super::*;
use crate::AxisDirection;
use crate::AxisLimit;
use crate::RequiredOrganSet;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    match StableId::new(value) {
        Ok(value) => value,
        Err(error) => panic!("fixture identity: {error}"),
    }
}

fn profile() -> UtilityProfile {
    let limits = || {
        vec![
            AxisLimit {
                axis: id("axis:0"),
                maximum: FixedQ32::ZERO,
            },
            AxisLimit {
                axis: id("axis:1"),
                maximum: FixedQ32::ZERO,
            },
        ]
    };
    UtilityProfile {
        profile_id: id("admission-profile"),
        axis_registry_digest: Digest32::of_bytes(b"axis"),
        normalization_manifest_digest: Digest32::of_bytes(b"normalization"),
        required_organs: RequiredOrganSet {
            organ_ids: vec![id("organ:0")],
        },
        dimensions: vec![(id("utility:0"), AxisDirection::Maximize)],
        risk_ceilings: limits(),
        resource_ceilings: limits(),
    }
}

fn original(
    candidate: &StableId,
    accumulator: &CandidateAccumulator,
    profile: &UtilityProfile,
) -> Result<Vec<CandidateRejectionReason>, NduError> {
    super::super::validate_required_organs(candidate, accumulator, profile)?;
    let mut reasons = Vec::new();
    if accumulator.hard_violation {
        reasons.push(CandidateRejectionReason::HardConstraintViolation);
    }
    if super::super::exceeds_any(candidate, &accumulator.risk, &profile.risk_ceilings)? {
        reasons.push(CandidateRejectionReason::RiskCeilingExceeded);
    }
    if super::super::exceeds_any(candidate, &accumulator.resource, &profile.resource_ceilings)? {
        reasons.push(CandidateRejectionReason::ResourceCeilingExceeded);
    }
    if reasons.is_empty() {
        super::super::finalize_candidate(
            candidate.clone(),
            CandidateAccumulator {
                organs: accumulator.organs.clone(),
                utility: accumulator.utility.clone(),
                risk: accumulator.risk.clone(),
                resource: accumulator.resource.clone(),
                uncertainty: accumulator.uncertainty.clone(),
                support_digests: accumulator.support_digests.clone(),
                hard_violation: accumulator.hard_violation,
            },
            profile,
        )?;
    }
    Ok(reasons)
}

#[test]
fn actual_native_admission_preserves_original_reasons_and_first_error() {
    let profile = profile();
    let candidate = id(&format!("candidate:{}", "x".repeat(118)));
    for organs in 0..2 {
        for hard in [false, true] {
            for risk in 0..6 {
                for resource in 0..6 {
                    for dimensions in 0..4 {
                        let mut accumulator = CandidateAccumulator {
                            hard_violation: hard,
                            ..Default::default()
                        };
                        if organs != 0 {
                            accumulator.organs.insert(id("organ:0"));
                        }
                        for (mode, values) in [
                            (risk, &mut accumulator.risk),
                            (resource, &mut accumulator.resource),
                        ] {
                            if mode != 0 && mode != 5 {
                                values.insert(
                                    id("axis:0"),
                                    FixedQ32::from_raw(if mode == 2 || mode == 4 { 1 } else { 0 }),
                                );
                            }
                            if mode <= 2 || mode == 5 {
                                values.insert(
                                    id("axis:1"),
                                    FixedQ32::from_raw(if mode == 5 { 1 } else { 0 }),
                                );
                            }
                        }
                        if dimensions & 1 != 0 {
                            accumulator.utility.insert(id("utility:0"), FixedQ32::ZERO);
                        }
                        if dimensions & 2 != 0 {
                            accumulator
                                .uncertainty
                                .insert(id("utility:0"), FixedQ32::ZERO);
                        }
                        assert_eq!(
                            admit(&candidate, &accumulator, &profile),
                            original(&candidate, &accumulator, &profile)
                        );
                    }
                }
            }
        }
    }
}

#[test]
fn native_missing_identity_keeps_complete_original_bytes() {
    let candidate = id(&"c".repeat(128));
    let organ = id(&"o".repeat(128));
    let mut profile = profile();
    profile.required_organs.organ_ids = vec![organ.clone()];
    let accumulator = CandidateAccumulator::default();
    assert_eq!(
        admit(&candidate, &accumulator, &profile),
        Err(NduError::MissingRequiredOrgan {
            candidate: candidate.to_string(),
            organ: organ.to_string(),
        })
    );
}

fn capacity_candidate() -> (UtilityProfile, CandidateAccumulator) {
    let mut profile = profile();
    profile.required_organs.organ_ids = (0..MAX_REQUIRED_ORGANS)
        .map(|index| id(&format!("organ:{index:02}")))
        .collect();
    profile.risk_ceilings = (0..MAX_RISK_RESOURCE_DIMENSIONS)
        .map(|index| AxisLimit {
            axis: id(&format!("risk:{index:02}")),
            maximum: FixedQ32::from_raw(i64::MAX),
        })
        .collect();
    profile.resource_ceilings = (0..MAX_RISK_RESOURCE_DIMENSIONS)
        .map(|index| AxisLimit {
            axis: id(&format!("resource:{index:02}")),
            maximum: FixedQ32::from_raw(i64::MAX),
        })
        .collect();
    profile.dimensions = (0..MAX_UTILITY_DIMENSIONS)
        .map(|index| (id(&format!("utility:{index:02}")), AxisDirection::Maximize))
        .collect();
    let accumulator = CandidateAccumulator {
        organs: profile.required_organs.organ_ids.iter().cloned().collect(),
        risk: profile
            .risk_ceilings
            .iter()
            .map(|limit| (limit.axis.clone(), FixedQ32::from_raw(i64::MIN)))
            .collect(),
        resource: profile
            .resource_ceilings
            .iter()
            .map(|limit| (limit.axis.clone(), FixedQ32::from_raw(i64::MAX)))
            .collect(),
        utility: profile
            .dimensions
            .iter()
            .map(|(axis, _)| (axis.clone(), FixedQ32::from_raw(i64::MAX)))
            .collect(),
        uncertainty: profile
            .dimensions
            .iter()
            .map(|(axis, _)| (axis.clone(), FixedQ32::from_raw(i64::MIN)))
            .collect(),
        ..Default::default()
    };
    (profile, accumulator)
}

#[test]
fn actual_native_admission_preserves_all_profile_boundaries_and_error_ordinals() {
    let candidate = id("candidate-at-capacity");
    let (profile, accumulator) = capacity_candidate();
    assert_eq!(admit(&candidate, &accumulator, &profile), Ok(Vec::new()));
    for index in 0..MAX_REQUIRED_ORGANS {
        let (profile, mut accumulator) = capacity_candidate();
        accumulator
            .organs
            .remove(&profile.required_organs.organ_ids[index]);
        accumulator.hard_violation = true;
        accumulator.utility.clear();
        assert_eq!(
            admit(&candidate, &accumulator, &profile),
            original(&candidate, &accumulator, &profile)
        );
    }
    for index in 0..MAX_RISK_RESOURCE_DIMENSIONS {
        for resource in [false, true] {
            let (profile, mut accumulator) = capacity_candidate();
            accumulator.hard_violation = true;
            accumulator.utility.clear();
            if resource {
                accumulator
                    .resource
                    .remove(&profile.resource_ceilings[index].axis);
            } else {
                accumulator.risk.remove(&profile.risk_ceilings[index].axis);
            }
            assert_eq!(
                admit(&candidate, &accumulator, &profile),
                original(&candidate, &accumulator, &profile)
            );
        }
    }
    for index in 0..MAX_UTILITY_DIMENSIONS {
        for uncertainty in [false, true] {
            let (profile, mut accumulator) = capacity_candidate();
            if uncertainty {
                accumulator.uncertainty.remove(&profile.dimensions[index].0);
            } else {
                accumulator.utility.remove(&profile.dimensions[index].0);
            }
            assert_eq!(
                admit(&candidate, &accumulator, &profile),
                original(&candidate, &accumulator, &profile)
            );
        }
    }
    for kind in 0..5 {
        let (mut profile, accumulator) = capacity_candidate();
        match kind {
            0 => profile.required_organs.organ_ids.push(id("organ:extra")),
            1 => profile.risk_ceilings.push(AxisLimit {
                axis: id("risk:extra"),
                maximum: FixedQ32::ZERO,
            }),
            2 => profile.resource_ceilings.push(AxisLimit {
                axis: id("resource:extra"),
                maximum: FixedQ32::ZERO,
            }),
            3 => profile
                .dimensions
                .push((id("utility:extra"), AxisDirection::Maximize)),
            4 => profile.dimensions.clear(),
            _ => unreachable!("fixture kind is bounded"),
        }
        assert!(matches!(
            admit_with(&candidate, &accumulator, &profile, |_, _, _| panic!(
                "unadmitted profile reached native boundary"
            )),
            Err(NduError::NativeBoundary(_))
        ));
    }
}

#[test]
fn native_refusal_and_malformed_reply_never_materialize_a_candidate() {
    let candidate = id("candidate");
    let profile = profile();
    let mut accumulator = CandidateAccumulator::default();
    accumulator.organs.insert(id("organ:0"));
    for words in [
        [2, 0, u64::MAX, 0],
        [1, 7, u64::MAX, 0],
        [1, 0, 0, 0],
        [1, 1, u64::MAX, 0],
        [1, 1, u64::MAX, 8],
        [1, 1, u64::MAX, 1],
        [1, 2, 0, 0],
        [1, 3, 2, 0],
        [1, 3, 0, 2],
        [1, 4, u64::MAX, 0],
        [1, 5, 1, 0],
        [1, 6, 1, 0],
    ] {
        let result = admit_with(
            &candidate,
            &accumulator,
            &profile,
            |_, output, workspace| {
                assert!(workspace.is_empty());
                for (slot, word) in output.chunks_exact_mut(8).zip(words) {
                    slot.copy_from_slice(&word.to_le_bytes());
                }
                Ok(REPLY_BYTES as u32)
            },
        );
        assert!(matches!(result, Err(NduError::NativeBoundary(_))));
    }
    for failure in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(19),
    ] {
        assert!(matches!(
            admit_with(&candidate, &accumulator, &profile, |_, _, _| Err(failure)),
            Err(NduError::NativeBoundary(_))
        ));
    }
    assert!(matches!(
        admit_with(&candidate, &accumulator, &profile, |_, _, _| Ok(31)),
        Err(NduError::NativeBoundary(_))
    ));
}
