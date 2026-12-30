use pretty_assertions::assert_eq;

use codex_hepta_types::StableId;

use super::*;
use crate::AxisDirection;
use crate::AxisValue;
use crate::RequiredOrganSet;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable id")
}

fn profile() -> UtilityProfile {
    UtilityProfile {
        profile_id: id("utility-v1"),
        axis_registry_digest: Digest32::of_bytes(b"axis-registry"),
        normalization_manifest_digest: Digest32::of_bytes(b"normalization"),
        dimensions: vec![
            (id("latency"), AxisDirection::Minimize),
            (id("success"), AxisDirection::Maximize),
        ],
        risk_ceilings: Vec::new(),
        resource_ceilings: Vec::new(),
        required_organs: RequiredOrganSet {
            organ_ids: Vec::new(),
        },
    }
}

#[test]
fn validated_scalarization_is_profile_bound_and_canonical() {
    let scalarization = ScalarizationProfile {
        profile_id: id("weights-v1"),
        weights: vec![
            AxisValue {
                axis: id("success"),
                value: FixedQ32::ONE,
            },
            AxisValue {
                axis: id("latency"),
                value: FixedQ32::ZERO,
            },
        ],
    };
    let validated = ValidatedScalarizationProfileV1::try_new(&profile(), scalarization)
        .expect("valid scalarization");
    assert_eq!(validated.profile().weights[0].axis, id("latency"));
    assert!(!validated.utility_profile_digest().is_zero());
    assert!(!validated.scalarization_digest().is_zero());
}

#[test]
fn incomplete_or_out_of_range_scalarization_is_rejected_before_owner_open() {
    let incomplete = ScalarizationProfile {
        profile_id: id("weights-v1"),
        weights: vec![AxisValue {
            axis: id("success"),
            value: FixedQ32::ONE,
        }],
    };
    assert!(matches!(
        ValidatedScalarizationProfileV1::try_new(&profile(), incomplete),
        Err(NduError::IncompleteScalarization)
    ));

    let invalid = ScalarizationProfile {
        profile_id: id("weights-v1"),
        weights: vec![
            AxisValue {
                axis: id("success"),
                value: FixedQ32::from_raw(FixedQ32::ONE.raw() + 1),
            },
            AxisValue {
                axis: id("latency"),
                value: FixedQ32::from_raw(/*raw*/ -1),
            },
        ],
    };
    assert!(matches!(
        ValidatedScalarizationProfileV1::try_new(&profile(), invalid),
        Err(NduError::InvalidWeight(_))
    ));
}

#[test]
fn profile_preflight_preserves_original_limits_and_error_order() {
    let make_weights = |utility: &UtilityProfile| ScalarizationProfile {
        profile_id: id("bounded-weights"),
        weights: utility
            .dimensions
            .iter()
            .enumerate()
            .map(|(index, (axis, _))| AxisValue {
                axis: axis.clone(),
                value: if index == 0 {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                },
            })
            .collect(),
    };
    let mut utility = profile();
    utility.dimensions = (0..8)
        .map(|index| (id(&format!("axis-{index}")), AxisDirection::Maximize))
        .collect();
    utility.risk_ceilings = (0..32)
        .map(|index| crate::AxisLimit {
            axis: id(&format!("risk-{index}")),
            maximum: FixedQ32::ZERO,
        })
        .collect();
    utility.resource_ceilings = (0..32)
        .map(|index| crate::AxisLimit {
            axis: id(&format!("resource-{index}")),
            maximum: FixedQ32::ZERO,
        })
        .collect();
    utility.required_organs.organ_ids =
        (0..32).map(|index| id(&format!("organ-{index}"))).collect();
    let boundary = utility.clone();
    let valid = ValidatedScalarizationProfileV1::try_new(&utility, make_weights(&utility))
        .expect("original closed bounds");
    assert_eq!(valid.profile().weights.len(), 8);
    assert_eq!(
        valid.utility_profile_digest(),
        canonical_utility_profile_digest(&utility).expect("canonical bounded profile")
    );

    utility
        .dimensions
        .push((id("axis-extra"), AxisDirection::Maximize));
    utility.required_organs.organ_ids.push(id("organ-extra"));
    utility.axis_registry_digest = Digest32::ZERO;
    utility.normalization_manifest_digest = Digest32::ZERO;
    assert_eq!(
        ValidatedScalarizationProfileV1::try_new(&utility, make_weights(&utility)),
        Err(NduError::EmptyProfileDigest("axis_registry"))
    );
    utility.axis_registry_digest = boundary.axis_registry_digest;
    assert_eq!(
        ValidatedScalarizationProfileV1::try_new(&utility, make_weights(&utility)),
        Err(NduError::EmptyProfileDigest("normalization_manifest"))
    );
    utility.normalization_manifest_digest = boundary.normalization_manifest_digest;
    assert_eq!(
        ValidatedScalarizationProfileV1::try_new(&utility, make_weights(&utility)),
        Err(NduError::DimensionLimitExceeded)
    );
    utility.dimensions = boundary.dimensions.clone();
    assert_eq!(
        ValidatedScalarizationProfileV1::try_new(&utility, make_weights(&utility)),
        Err(NduError::RequiredOrganLimitExceeded)
    );

    for resource in [false, true] {
        let mut wider = boundary.clone();
        let limits = if resource {
            &mut wider.resource_ceilings
        } else {
            &mut wider.risk_ceilings
        };
        limits.push(crate::AxisLimit {
            axis: id("limit-extra"),
            maximum: FixedQ32::ZERO,
        });
        assert_eq!(
            ValidatedScalarizationProfileV1::try_new(&wider, make_weights(&wider)),
            Err(NduError::DimensionLimitExceeded)
        );
    }
}

#[test]
fn weight_count_precedes_duplicates_only_for_wrong_sized_weights() {
    let utility = profile();
    let duplicate = AxisValue {
        axis: id("success"),
        value: FixedQ32::ZERO,
    };
    let wrong_count = ScalarizationProfile {
        profile_id: id("wrong-count"),
        weights: vec![duplicate.clone(); 3],
    };
    assert_eq!(
        ValidatedScalarizationProfileV1::try_new(&utility, wrong_count.clone()),
        Err(NduError::IncompleteScalarization)
    );
    let equal_count = ScalarizationProfile {
        profile_id: id("equal-count"),
        weights: vec![duplicate; 2],
    };
    assert_eq!(
        ValidatedScalarizationProfileV1::try_new(&utility, equal_count),
        Err(NduError::DuplicateAxis("success".to_string()))
    );

    let mut invalid_utility = utility;
    invalid_utility.risk_ceilings.push(crate::AxisLimit {
        axis: id("invalid-risk"),
        maximum: FixedQ32::from_raw(/*raw*/ -1),
    });
    assert_eq!(
        ValidatedScalarizationProfileV1::try_new(&invalid_utility, wrong_count),
        Err(NduError::NegativeCeiling("invalid-risk".to_string()))
    );
}

#[test]
fn consumed_unsorted_weights_keep_both_original_canonical_digests() {
    let mut utility = profile();
    utility.dimensions.reverse();
    let scalarization = ScalarizationProfile {
        profile_id: id("unsorted-weights"),
        weights: vec![
            AxisValue {
                axis: id("success"),
                value: FixedQ32::ONE,
            },
            AxisValue {
                axis: id("latency"),
                value: FixedQ32::ZERO,
            },
        ],
    };
    let utility_digest = canonical_utility_profile_digest(&utility).expect("utility digest");
    let scalarization_digest =
        canonical_scalarization_digest(&scalarization).expect("weights digest");
    let validated = ValidatedScalarizationProfileV1::try_new(&utility, scalarization)
        .expect("consumed valid weights");
    assert_eq!(validated.utility_profile_digest(), utility_digest);
    assert_eq!(validated.scalarization_digest(), scalarization_digest);
    let normalized = validated.into_profile();
    assert_eq!(normalized.weights[0].axis, id("latency"));
    assert_eq!(normalized.weights[1].axis, id("success"));
    assert_eq!(
        canonical_scalarization_digest(&normalized).expect("normalized digest"),
        scalarization_digest
    );
}
