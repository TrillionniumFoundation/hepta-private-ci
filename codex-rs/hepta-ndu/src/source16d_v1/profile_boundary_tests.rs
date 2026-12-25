use std::any::TypeId;
use std::fmt::Debug;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super as source;
use crate::AxisValue;
use crate::NduError;
use crate::PreferenceState;
use crate::SubjectClass;

fn checked<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

#[test]
fn raw_zero_identity_stays_in_the_source_profile() {
    let source_profile = checked(source::admit_z_conversion_profile(
        source::NduZConversionProfileV1 {
            units_digest: digest("profile-zero-units"),
            driver_dimension: 1,
            utility_dimension: 1,
            source_coordinates: source::ZCoordinateConventionV1::OriginalIncrement,
            whitening_lower: Vec::new(),
            maximum_absolute_z: 1.0,
        },
    ));
    let current_profile = checked(crate::admit_z_conversion_profile(
        crate::NduZConversionProfileV1 {
            units_digest: digest("profile-zero-units"),
            driver_dimension: 1,
            utility_dimension: 1,
            source_coordinates: crate::ZCoordinateConventionV1::OriginalIncrement,
            whitening_lower: Vec::new(),
            maximum_absolute_z: 1.0,
        },
    ));
    let positive = vec![vec![0.0]];
    let negative = vec![vec![-0.0]];
    let source_digest = digest("same-zero-source");
    let source_positive = checked(source::convert_z_to_original_q24(
        &positive,
        source_digest,
        &source_profile,
    ));
    let source_negative = checked(source::convert_z_to_original_q24(
        &negative,
        source_digest,
        &source_profile,
    ));
    let current_positive = checked(crate::convert_z_to_original_q24(
        &positive,
        source_digest,
        &current_profile,
    ));
    let current_negative = checked(crate::convert_z_to_original_q24(
        &negative,
        source_digest,
        &current_profile,
    ));

    assert_ne!(
        source_positive.receipt_digest,
        source_negative.receipt_digest
    );
    assert_eq!(
        current_positive.receipt_digest(),
        current_negative.receipt_digest()
    );
    assert_eq!(
        source_negative.q24_raw.as_slice(),
        current_negative.q24_raw()
    );
    assert_eq!(
        source_negative.original_z[0][0].to_bits(),
        (-0.0_f64).to_bits()
    );
    assert_eq!(source_negative.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(current_negative.authority(), AuthorityPosture::DENY_ALL);
    let migrated = checked(source::migrate_z_q24_receipt_v1(
        &source_negative,
        &negative,
        &source_profile,
    ));
    assert_eq!(
        migrated.legacy_receipt_digest(),
        source_negative.receipt_digest
    );
    checked(migrated.validate(&source_profile));
    assert_eq!(
        source::validate_z_q24_receipt_v1(&source_negative, &positive, &source_profile),
        Err(source::NduEvidenceV2Error::InvalidLegacyReceipt),
    );
}

#[test]
fn public_source_receipts_and_current_sealed_receipts_have_distinct_types() {
    assert_ne!(
        TypeId::of::<source::NduIterationReceiptV1>(),
        TypeId::of::<crate::NduIterationReceiptV1>(),
    );
    assert_ne!(
        TypeId::of::<source::ZQ24ConversionReceiptV1>(),
        TypeId::of::<crate::ZQ24ConversionReceiptV1>(),
    );
    assert_ne!(
        TypeId::of::<source::NduIterationReceiptV2>(),
        TypeId::of::<crate::NduIterationReceiptV2>(),
    );
    assert_ne!(
        TypeId::of::<source::NduMigratedIterationReceiptV2>(),
        TypeId::of::<source::NduIterationReceiptV2>(),
    );
    assert_ne!(
        TypeId::of::<source::GroupDecisionTraceV1>(),
        TypeId::of::<crate::GroupDecisionTraceV1>(),
    );
}

#[test]
fn context_free_legacy_binding_does_not_upgrade_the_shared_solver_step() {
    let subject_id = checked(StableId::new("source-profile-subject"));
    let axis = checked(StableId::new("quality"));
    let initial = checked(PreferenceState::genesis(
        subject_id.clone(),
        SubjectClass::Agent,
        vec![AxisValue {
            axis: axis.clone(),
            value: FixedQ32::ZERO,
        }],
    ));
    let (_, _, steps) = checked(crate::solve_preference_target(
        initial,
        vec![AxisValue {
            axis,
            value: FixedQ32::ONE,
        }],
        FixedQ32::from_raw(1_i64 << 30),
    ));
    let step = steps
        .first()
        .unwrap_or_else(|| panic!("one original solver step"));
    let generation = checked(Generation::new(1));
    let source_context = source::NduIterationContextV1 {
        subject_id: subject_id.clone(),
        subject_class: SubjectClass::Agent,
        objective_digest: digest("objective"),
        generation,
        event_digest: digest("event"),
        coefficient_digest: digest("coefficient"),
    };
    let current_context = crate::NduIterationContextV1 {
        subject_id,
        subject_class: SubjectClass::Agent,
        objective_digest: digest("objective"),
        generation,
        event_digest: digest("event"),
        coefficient_digest: digest("coefficient"),
    };
    let legacy = checked(source::bind_legacy_solver_iteration_receipt_v1(
        &source_context,
        step,
    ));
    assert_eq!(legacy.authority, AuthorityPosture::DENY_ALL);
    let expected = NduError::InvalidSolverReceipt("solve context mismatch or unbound legacy step");
    assert_eq!(
        source::bind_solver_iteration_receipt_v1(&source_context, step),
        Err(expected.clone()),
    );
    assert_eq!(
        crate::bind_solver_iteration_receipt_v1(&current_context, step),
        Err(expected),
    );
    assert_eq!(step.source_context_digest(), None);
}
