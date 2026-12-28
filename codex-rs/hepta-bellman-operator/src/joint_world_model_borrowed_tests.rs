use super::*;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("borrowed prediction fixture: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    checked(StableId::new(value))
}

fn model(tag: &str) -> JointWorldModelV1 {
    let samples = (0..3)
        .map(|i| WorldModelSampleV1 {
            sample_id: id(&format!("{tag}-{i}")),
            state_id: id("state"),
            action_id: id("action"),
            next_state_id: id("next"),
            outcome: if i < 2 { FixedQ32::ZERO } else { FixedQ32::ONE },
            evidence_digest: Digest32::of_bytes(format!("{tag}-evidence-{i}").as_bytes()),
        })
        .collect();
    checked(fit_joint_transition_model(
        id("model"),
        Digest32::of_bytes(tag.as_bytes()),
        samples,
    ))
}

#[test]
fn borrowed_shape_materializes_the_original_complete_prediction() {
    let model = model("complete");
    let original_model = model.clone();
    let original = checked(predict_joint_transition(
        &model,
        &id("state"),
        &id("action"),
    ));
    let view = checked(borrow_joint_transition_v2(
        &model,
        &id("state"),
        &id("action"),
    ));
    assert_eq!(joint_transition_pair_count_v2(&model), 1);
    assert_eq!((view.sample_count(), view.atom_count()), (3, 2));
    let returned = view.into_owned_prediction();
    assert_eq!(returned, original);
    assert_eq!(
        returned
            .atoms
            .iter()
            .map(|a| a.sources.len())
            .sum::<usize>(),
        3
    );
    assert_eq!(
        (returned.synthetic, returned.authority),
        (true, AuthorityPosture::DENY_ALL)
    );
    assert_eq!(model, original_model);
}

#[test]
fn retained_view_borrows_stored_keys_not_temporary_lookup_ids() {
    let model = model("keys");
    let view = {
        let state = id("state");
        let action = id("action");
        checked(borrow_joint_transition_v2(&model, &state, &action))
    };
    let returned = view.into_owned_prediction();
    assert_eq!(
        returned,
        checked(predict_joint_transition(
            &model,
            &id("state"),
            &id("action")
        )),
    );
}

#[test]
fn missing_pair_and_detached_prediction_do_not_replace_model_source() {
    let first = model("first");
    let second = model("second");
    assert!(matches!(
        borrow_joint_transition_v2(&first, &id("missing"), &id("action")),
        Err(WorldModelError::UnsupportedStateAction),
    ));
    let original = checked(predict_joint_transition(
        &first,
        &id("state"),
        &id("action"),
    ));
    let mut detached = original.clone();
    detached.sample_count = 0;
    detached.atoms[0].sources.clear();
    detached.synthetic = false;
    let first_return = checked(borrow_joint_transition_v2(
        &first,
        &id("state"),
        &id("action"),
    ))
    .into_owned_prediction();
    let second_return = checked(borrow_joint_transition_v2(
        &second,
        &id("state"),
        &id("action"),
    ))
    .into_owned_prediction();
    assert_eq!(first_return, original);
    assert_ne!(first_return, detached);
    assert_ne!(first_return.model_digest, second_return.model_digest);
    assert_eq!(
        second_return,
        checked(predict_joint_transition(
            &second,
            &id("state"),
            &id("action")
        )),
    );
}
