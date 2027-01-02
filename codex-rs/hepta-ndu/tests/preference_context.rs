use codex_hepta_ndu::AxisValue;
use codex_hepta_ndu::NduError;
use codex_hepta_ndu::NduIterationContextV1;
use codex_hepta_ndu::PreferenceState;
use codex_hepta_ndu::SubjectClass;
use codex_hepta_ndu::bind_solver_iteration_receipt_v1;
use codex_hepta_ndu::solve_preference_target;
use codex_hepta_ndu::solve_preference_target_with_context_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid fixture identifier: {error:?}"))
}

fn context() -> NduIterationContextV1 {
    NduIterationContextV1 {
        subject_id: id("context-agent"),
        subject_class: SubjectClass::Agent,
        objective_digest: Digest32::of_bytes(b"objective"),
        generation: Generation::new(1)
            .unwrap_or_else(|error| panic!("nonzero generation: {error:?}")),
        event_digest: Digest32::of_bytes(b"event"),
        coefficient_digest: Digest32::of_bytes(b"coefficient"),
    }
}

fn values(raw: i64) -> Vec<AxisValue> {
    ["accuracy", "quality"]
        .into_iter()
        .map(|axis| AxisValue {
            axis: id(axis),
            value: FixedQ32::from_raw(raw),
        })
        .collect()
}

fn initial(raw: i64) -> PreferenceState {
    PreferenceState::genesis(id("context-agent"), SubjectClass::Agent, values(raw))
        .unwrap_or_else(|error| panic!("bounded initial values: {error:?}"))
}

#[test]
fn normalized_input_is_sealed_once_for_every_step_and_preserves_numerical_output() {
    let context = context();
    let initial = initial(0);
    let target = values(FixedQ32::ONE.raw());
    let eta = FixedQ32::from_raw(1_i64 << 30);
    let bound =
        solve_preference_target_with_context_v1(initial.clone(), target.clone(), eta, &context)
            .expect("source-bound solve");
    let mut reversed_initial = initial.clone();
    reversed_initial.values.reverse();
    let mut reversed_target = target.clone();
    reversed_target.reverse();
    assert_eq!(
        solve_preference_target_with_context_v1(reversed_initial, reversed_target, eta, &context),
        Ok(bound.clone()),
        "canonical axis order must not change the solve or its sealed source"
    );

    let (legacy_state, legacy_termination, legacy_steps) =
        solve_preference_target(initial, target, eta).expect("legacy numerical solve");
    let (state, termination, steps) = bound;
    assert_eq!((state, termination), (legacy_state, legacy_termination));
    assert_eq!(steps.len(), legacy_steps.len());
    let first = bind_solver_iteration_receipt_v1(&context, &steps[0])
        .expect("first source-bound step")
        .solve_input_digest();
    for step in &steps {
        let canonical = bind_solver_iteration_receipt_v1(&context, step)
            .expect("every step keeps its original source");
        canonical.validate().expect("validated canonical receipt");
        assert_eq!(canonical.solve_input_digest(), first);
        assert!(!canonical.authority().grants_any());
    }
}

#[test]
fn solve_input_seals_the_actual_initial_state_with_the_same_context_target_and_eta() {
    let context = context();
    let mut inputs = std::collections::BTreeSet::new();
    for raw in [0, 1_i64 << 29] {
        let (_, _, steps) = solve_preference_target_with_context_v1(
            initial(raw),
            values(FixedQ32::ONE.raw()),
            FixedQ32::from_raw(1_i64 << 30),
            &context,
        )
        .expect("source-bound solve");
        let canonical =
            bind_solver_iteration_receipt_v1(&context, &steps[0]).expect("source-bound first step");
        assert!(inputs.insert(canonical.solve_input_digest()));
    }
}

#[test]
fn invalid_context_and_subject_are_rejected_before_numeric_validation() {
    let mut context = context();
    context.objective_digest = Digest32::ZERO;
    assert_eq!(
        solve_preference_target_with_context_v1(
            initial(0),
            values(FixedQ32::ONE.raw()),
            FixedQ32::ZERO,
            &context,
        ),
        Err(NduError::EmptyProtocolDigest("objective"))
    );
    context.objective_digest = Digest32::of_bytes(b"objective");
    context.subject_id = id("another-agent");
    assert_eq!(
        solve_preference_target_with_context_v1(
            initial(0),
            values(FixedQ32::ONE.raw()),
            FixedQ32::ZERO,
            &context,
        ),
        Err(NduError::ProtocolSubjectMismatch)
    );
}
