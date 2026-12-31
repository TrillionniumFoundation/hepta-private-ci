use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::ActionClass;
use crate::ConfirmationPolicy;
use crate::Constraint;
use crate::ConstraintClass;
use crate::ConstraintRelation;
use crate::ObjectiveError;
use crate::PredicateTerminality;
use crate::SoftDirection;
use crate::SoftPreference;
use crate::SourceTrust;
use crate::SuccessPredicate;
use crate::model::ObjectiveSourceEnvelope;

use super::canonicalize_with;
use super::codec;

// The reference keeps the complete original compiler and helpers, the real
// owner types and the same existing scalar-feasibility boundary.
#[allow(dead_code)]
mod original {
    include!("../../../hia/tests/fixtures/objective_compile_plan/compiler_core.rs.inc");

    pub(super) fn conflict(
        source: &ObjectiveSourceEnvelope,
        ids: Vec<StableId>,
    ) -> ObjectiveConflictReceipt {
        conflict_receipt(source, ids)
    }
}

fn id(value: &str) -> StableId {
    match StableId::new(value) {
        Ok(value) => value,
        Err(error) => panic!("fixture ID: {error:?}"),
    }
}

fn source(counts: [usize; 5]) -> ObjectiveSourceEnvelope {
    ObjectiveSourceEnvelope {
        request_id: id("request-plan"),
        principal_scope: id("principal:plan"),
        revision: Revision::new(u64::MAX).unwrap(),
        source_trust: SourceTrust::PrincipalStructured,
        source_digest: Digest32::of_bytes(b"original-plan-source"),
        schema_digest: Digest32::of_bytes(b"original-plan-schema"),
        constraints: (0..counts[0])
            .rev()
            .map(|index| Constraint {
                id: id(&format!("constraint-{index:03}")),
                class: [
                    ConstraintClass::Task,
                    ConstraintClass::Constitutional,
                    ConstraintClass::Environment,
                    ConstraintClass::Principal,
                ][index % 4],
                axis: id(&format!("axis-{:03}", index % 17)),
                relation: ConstraintRelation::AtMost,
                bound: FixedQ32::from_raw(if index % 2 == 0 { i64::MIN } else { i64::MAX }),
                evidence_source: id(&format!("evidence-{index:03}")),
            })
            .collect(),
        success_predicates: (0..counts[1])
            .rev()
            .map(|index| SuccessPredicate {
                id: id(&format!("predicate-{index:03}")),
                axis: id(&format!("axis-{:03}", index % 13)),
                relation: ConstraintRelation::AtLeast,
                bound: FixedQ32::from_raw(i64::MIN + i64::try_from(index).unwrap()),
                evidence_source: id(&format!("observer-{index:03}")),
                terminality: if index % 2 == 0 {
                    PredicateTerminality::Intermediate
                } else {
                    PredicateTerminality::Terminal
                },
            })
            .collect(),
        allowed_actions: (0..counts[2])
            .rev()
            .map(|index| ActionClass {
                id: id(&format!("action-{index:03}")),
                confirmation: if index % 2 == 0 {
                    ConfirmationPolicy::Required
                } else {
                    ConfirmationPolicy::NotRequired
                },
            })
            .collect(),
        forbidden_actions: (0..counts[3])
            .rev()
            .map(|index| id(&format!("action-{:03}", index / 2)))
            .collect(),
        soft_preferences: (0..counts[4])
            .rev()
            .map(|index| SoftPreference {
                dimension: id(&format!("dimension-{index:03}")),
                direction: if index % 2 == 0 {
                    SoftDirection::Maximize
                } else {
                    SoftDirection::Minimize
                },
                weight: FixedQ32::from_raw(i64::try_from(index).unwrap()),
            })
            .collect(),
    }
}

#[test]
fn complete_original_compiler_matches_native_plan_at_original_bounds() {
    let mut cases = vec![source([0; 5]), source([256, 128, 127, 128, 64])];
    let mut explicit = source([256, 128, 127, 0, 64]);
    explicit.allowed_actions.push(ActionClass {
        id: id("abstain"),
        confirmation: ConfirmationPolicy::NotRequired,
    });
    cases.push(explicit);
    for size in 0..24 {
        cases.push(source([size * 7, size * 5, size * 3, size * 4, size * 2]));
        cases.push(source([size * 7, size * 5, size * 3, 0, size * 2]));
    }
    let mut long = source([8, 7, 6, 0, 5]);
    for (index, constraint) in long.constraints.iter_mut().enumerate() {
        constraint.id = id(&format!("{}-{index:03}", "C".repeat(124)));
        constraint.axis = id(&format!("{}-{index:03}", "A".repeat(124)));
    }
    for (index, predicate) in long.success_predicates.iter_mut().enumerate() {
        predicate.id = id(&format!("{}-{index:03}", "P".repeat(124)));
        predicate.axis = id(&format!("{}-{index:03}", "A".repeat(124)));
    }
    cases.push(long);
    let mut over_limit = source([0, 0, 128, 0, 0]);
    cases.push(over_limit.clone());
    over_limit.forbidden_actions.push(id("abstain"));
    cases.push(over_limit);
    let mut duplicate = source([2, 1, 0, 0, 0]);
    duplicate.success_predicates[0].id = duplicate.constraints[0].id.clone();
    cases.push(duplicate);
    let mut authority = source([1, 0, 1, 0, 0]);
    authority.source_trust = SourceTrust::UntrustedEvidence;
    cases.push(authority);

    for mut value in cases {
        for _ in 0..2 {
            assert_eq!(
                original::compile(value.clone()),
                crate::compiler::compile(value.clone())
            );
            value.constraints.reverse();
            value.success_predicates.reverse();
            value.allowed_actions.reverse();
            value.forbidden_actions.reverse();
            value.soft_preferences.reverse();
        }
    }
}

#[test]
fn original_full_overlap_replay_and_scalar_first_precedence_are_preserved() {
    let value = source([0, 0, 3, 6, 0]);
    let legacy = original::conflict(
        &value,
        vec![id("action-000"), id("action-001"), id("action-002")],
    );
    for published in [
        Some(legacy.conflict_digest),
        Some(Digest32::of_bytes(b"other")),
        None,
    ] {
        assert_eq!(
            original::compile_with_published_conflict(value.clone(), published),
            crate::compiler::compile_with_published_conflict(value.clone(), published)
        );
    }
    assert_eq!(
        crate::compiler::compile_with_published_conflict(value, Some(legacy.conflict_digest)),
        Ok(Err(legacy.clone()))
    );
    let mut scalar = source([2, 0, 3, 6, 0]);
    scalar.constraints[0].axis = id("same-axis");
    scalar.constraints[0].relation = ConstraintRelation::AtLeast;
    scalar.constraints[0].bound = FixedQ32::from_raw(i64::MAX);
    scalar.constraints[1].axis = id("same-axis");
    scalar.constraints[1].relation = ConstraintRelation::AtMost;
    scalar.constraints[1].bound = FixedQ32::from_raw(i64::MIN);
    let expected =
        original::compile_with_published_conflict(scalar.clone(), Some(legacy.conflict_digest));
    assert_eq!(
        crate::compiler::compile_with_published_conflict(scalar, Some(legacy.conflict_digest)),
        expected
    );
    assert!(
        matches!(expected, Ok(Err(ref conflict)) if conflict.conflicting_ids == vec![id("constraint-000"), id("constraint-001")])
    );
}

#[test]
fn corrupt_native_plans_never_publish_partial_original_objects() {
    let value = source([4, 3, 3, 6, 2]);
    let (_, layout) = codec::encode(&value).unwrap();
    let replacements: [(usize, u64); 13] = [
        (0, 0),
        (8, 5),
        (48, 0),
        (56, 0),
        (64, 128),
        (72, 0),
        (80, 3),
        (88, 1),
        (96, 1),
        (layout.permutations[0], 4),
        (layout.lower_bounds, 7),
        (layout.overlap_flags, 0),
        (layout.forbidden_flags, 0),
    ];
    for (at, replacement) in replacements {
        let mut candidate = value.clone();
        let result = canonicalize_with(&mut candidate, |input, output, workspace| {
            let written = codex_utils_hia_native::objective_compile_plan(input, output, workspace)?;
            output[at..at + 8].copy_from_slice(&replacement.to_le_bytes());
            Ok(written)
        });
        assert!(matches!(result, Err(ObjectiveError::NativeBoundary)));
        assert_eq!(candidate, value);
    }
    for group in 0..5 {
        let mut candidate = value.clone();
        let result = canonicalize_with(&mut candidate, |input, output, workspace| {
            let written = codex_utils_hia_native::objective_compile_plan(input, output, workspace)?;
            let at = layout.permutations[group];
            let repeated = output[at..at + 8].to_vec();
            output[at + 8..at + 16].copy_from_slice(&repeated);
            Ok(written)
        });
        assert!(matches!(result, Err(ObjectiveError::NativeBoundary)));
        assert_eq!(candidate, value);
    }
    let mut candidate = value.clone();
    let result = canonicalize_with(&mut candidate, |input, output, workspace| {
        let _ = codex_utils_hia_native::objective_compile_plan(input, output, workspace)?;
        Ok(u32::MAX)
    });
    assert!(matches!(result, Err(ObjectiveError::NativeBoundary)));
    assert_eq!(candidate, value);
}
