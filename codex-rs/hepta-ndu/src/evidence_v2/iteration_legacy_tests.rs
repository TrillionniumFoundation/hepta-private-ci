use crate::NduEvidenceV2Error;
use crate::migrate_iteration_receipt_v1;
use crate::validate_iteration_receipt_v1;

use codex_hepta_types::FixedQ32;

use crate::AxisValue;
use crate::PreferenceState;
use crate::solve_preference_target_with_context_v1;

use super::*;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid id")
}

#[test]
fn v1_validation_and_v2_migration_recompute_every_field() {
    let context = NduIterationContextV1 {
        subject_id: id("agent-a"),
        subject_class: SubjectClass::Agent,
        objective_digest: digest("objective"),
        generation: Generation::new(7).expect("generation"),
        event_digest: digest("event"),
        coefficient_digest: digest("coefficient"),
    };
    let initial = PreferenceState::genesis(
        context.subject_id.clone(),
        context.subject_class,
        vec![AxisValue {
            axis: id("quality"),
            value: FixedQ32::ZERO,
        }],
    )
    .expect("genesis");
    let (_, _, receipts) = solve_preference_target_with_context_v1(
        initial,
        vec![AxisValue {
            axis: id("quality"),
            value: FixedQ32::ONE,
        }],
        FixedQ32::from_raw(1_i64 << 30),
        &context,
    )
    .expect("solve");
    let legacy = bind_solver_iteration_receipt_v1(&context, receipts.first().expect("receipt"))
        .expect("legacy binding");
    validate_iteration_receipt_v1(&legacy).expect("valid legacy");
    let migrated = migrate_iteration_receipt_v1(&legacy).expect("migration");
    migrated.validate().expect("valid v2");

    let mut corrupted = legacy;
    corrupted.residual_raw = corrupted.residual_raw.saturating_add(1);
    assert_eq!(
        validate_iteration_receipt_v1(&corrupted),
        Err(NduEvidenceV2Error::DigestMismatch)
    );
}
