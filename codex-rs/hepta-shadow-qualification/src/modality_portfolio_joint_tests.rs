use super::*;

use codex_hepta_bellman_operator::JointEntropicError;
use codex_hepta_bellman_operator::WorldModelError;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use codex_hepta_ndu::Mp1ConfigV1 as ConfigV1;
use codex_hepta_ndu::Mp1PhaseV1 as PhaseV1;
use codex_hepta_ndu::Mp1PolicyV1 as PolicyV1;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn config(policy: PolicyV1) -> ConfigV1 {
    ConfigV1 {
        session_id: 9,
        q_index: 3,
        q_digest: digest("goal"),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: [
            digest("text"),
            digest("audio"),
            digest("image"),
            digest("video"),
        ],
        policy,
    }
}

fn mapping() -> [(ModalityV1, StableId); 4] {
    [
        (ModalityV1::Video, id("video")),
        (ModalityV1::Text, id("text")),
        (ModalityV1::Image, id("image")),
        (ModalityV1::Audio, id("audio")),
    ]
}

fn scope() -> Mp1JointScopeV1 {
    Mp1JointScopeV1 {
        objective_digest: digest("objective"),
        generator_snapshot_digest: digest("generator"),
        state_encoding_digest: digest("state-map"),
        reward_contract_digest: digest("net-reward"),
        utility_units_digest: digest("utility-units"),
    }
}

fn model(rows: &[(&str, &str, i64)]) -> JointWorldModelV1 {
    let samples = rows
        .iter()
        .enumerate()
        .map(|(index, (action, successor, outcome))| WorldModelSampleV1 {
            sample_id: id(&format!("sample-{index}")),
            state_id: id("state"),
            action_id: id(action),
            next_state_id: id(successor),
            outcome: FixedQ32::from_raw(*outcome),
            evidence_digest: digest(&format!("evidence-{index}")),
        })
        .collect();
    fit_joint_transition_model(id("model"), digest("dataset"), samples).unwrap()
}

fn target(entries: &[(&str, f64)]) -> FrozenJointEntropicTargetV1 {
    FrozenJointEntropicTargetV1::new(
        id("target"),
        digest("net-reward"),
        /*eta*/ 1.0,
        entries
            .iter()
            .map(|(state, value)| (id(state), *value))
            .collect(),
    )
    .unwrap()
}

fn context<'a>(
    owner: &SessionV1,
    model: &'a JointWorldModelV1,
    target: &'a FrozenJointEntropicTargetV1,
) -> FrozenMp1JointContextV1<'a> {
    FrozenMp1JointContextV1::new(
        owner,
        model,
        target,
        state_binding(owner),
        mapping(),
        scope(),
    )
    .unwrap()
}

fn state_binding(owner: &SessionV1) -> Mp1StateBindingV1 {
    Mp1StateBindingV1 {
        owner_context_digest: owner.decision_context_digest(),
        state_id: id("state"),
        encoding_digest: digest("state-map"),
    }
}

fn emit(context: &FrozenMp1JointContextV1<'_>, value: f64) -> Mp1EmitValueV1 {
    Mp1EmitValueV1 {
        context_digest: context.digest(),
        value,
        source_digest: digest("terminal-evidence"),
        utility_units_digest: digest("utility-units"),
        reward_contract_digest: digest("net-reward"),
        decoder_cost_macs: 330_240,
    }
}

fn control() -> WorkControlV1 {
    WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 100,
    )
    .unwrap()
    .0
}

#[test]
fn named_modalities_survive_scrambled_order_and_all_can_win() {
    let names = ["text", "audio", "image", "video"];
    let modalities = [
        ModalityV1::Text,
        ModalityV1::Audio,
        ModalityV1::Image,
        ModalityV1::Video,
    ];
    let frozen_target = target(&[("next", 0.0)]);
    for (winner, modality) in modalities.into_iter().enumerate() {
        let rows: Vec<_> = names
            .iter()
            .enumerate()
            .map(|(index, name)| {
                (
                    *name,
                    "next",
                    if index == winner {
                        FixedQ32::ONE.raw() * 3 / 4
                    } else {
                        0
                    },
                )
            })
            .collect();
        let fitted = model(&rows);
        let mut owner = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
        let frozen = context(&owner, &fitted, &frozen_target);
        let mut expected = owner.snapshot();
        expected.remaining_macs -= 8_704;
        expected.version += 1;
        expected.counts[winner] += 1;
        expected.phase = PhaseV1::AwaitRefinement(modality);
        let result = choose_mp1_joint_v1(
            &mut owner,
            &frozen,
            emit(&frozen, /*value*/ 0.1),
            &control(),
        )
        .unwrap();
        assert_eq!(
            (result.before, result.after, owner.snapshot()),
            (frozen.snapshot(), expected, expected)
        );
        assert_eq!(
            (
                result.selected.action,
                result.selected.cost_macs,
                result.authority
            ),
            (
                ActionV1::Refine(modality),
                8_704,
                AuthorityPosture::DENY_ALL
            )
        );
        let table = result.refinement_table.unwrap();
        assert_eq!(
            (table.estimates().len(), table.structural_work_units()),
            (4, 12)
        );
        assert!(expected.remaining_macs >= 330_240);
    }
}

#[test]
fn joint_reward_continuation_dependence_changes_actual_owner_choice() {
    let half = FixedQ32::ONE.raw() / 2;
    let fitted = model(&[
        ("text", "low", -half),
        ("text", "high", half),
        ("audio", "low", half),
        ("audio", "high", -half),
        ("image", "fixed", -half),
        ("video", "fixed", -half),
    ]);
    let frozen_target = target(&[("low", -0.5), ("high", 0.5), ("fixed", 0.0)]);
    let mut owner = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let frozen = context(&owner, &fitted, &frozen_target);
    let result = choose_mp1_joint_v1(
        &mut owner,
        &frozen,
        emit(&frozen, /*value*/ -0.2),
        &control(),
    )
    .unwrap();
    assert_eq!(result.selected.action, ActionV1::Refine(ModalityV1::Audio));
    let table = result.refinement_table.unwrap();
    assert!((table.estimates()[0].value_f64 + 1.0_f64.cosh().ln()).abs() < 1e-12);
    assert!(table.estimates()[1].value_f64.abs() < 1e-12);
}

#[test]
fn full_owner_identity_rejects_same_latents_with_different_goal_or_policy() {
    let fitted = model(&[("text", "next", 0)]);
    let frozen_target = target(&[("next", 0.0)]);
    let original = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let frozen = context(&original, &fitted, &frozen_target);
    for mutation in 0..4 {
        let mut changed = config(PolicyV1::Adaptive);
        match mutation {
            0 => changed.q_index = 4,
            1 => changed.q_digest = digest("another-goal"),
            2 => changed.session_id = 10,
            _ => changed.policy = PolicyV1::Clean,
        }
        let mut owner = SessionV1::new(changed).unwrap();
        let before = owner.clone();
        assert_eq!(
            owner.snapshot().joint_digest(),
            frozen.snapshot().joint_digest()
        );
        assert_ne!(
            owner.decision_context_digest(),
            original.decision_context_digest()
        );
        assert!(matches!(
            FrozenMp1JointContextV1::new(
                &owner,
                &fitted,
                &frozen_target,
                state_binding(&original),
                mapping(),
                scope()
            ),
            Err(Mp1JointErrorV1::InvalidBinding("state context/encoding"))
        ));
        assert_eq!(
            choose_mp1_joint_v1(
                &mut owner,
                &frozen,
                emit(&frozen, /*value*/ 0.0),
                &control()
            ),
            Err(Mp1JointErrorV1::SnapshotMismatch)
        );
        assert_eq!(owner, before);
    }
}

#[test]
fn invalid_emit_declarations_never_mutate_even_a_clean_owner() {
    let fitted = model(&[("text", "next", 0)]);
    let frozen_target = target(&[("next", 0.0)]);
    let mut owner = SessionV1::new(config(PolicyV1::Clean)).unwrap();
    let frozen = context(&owner, &fitted, &frozen_target);
    let before = owner.clone();
    for mutation in 0..8 {
        let mut terminal = emit(&frozen, /*value*/ 0.0);
        match mutation {
            0 => terminal.context_digest = digest("stale-context"),
            1 => terminal.utility_units_digest = digest("other-units"),
            2 => terminal.reward_contract_digest = digest("other-contract"),
            3 => terminal.decoder_cost_macs -= 1,
            4 => terminal.source_digest = Digest32::ZERO,
            5 => terminal.value = f64::NAN,
            6 => terminal.value = f64::INFINITY,
            _ => terminal.value = f64::NEG_INFINITY,
        }
        assert!(matches!(
            choose_mp1_joint_v1(&mut owner, &frozen, terminal, &control()),
            Err(Mp1JointErrorV1::EmitMismatch(_))
        ));
        assert_eq!(owner, before);
    }
}

#[test]
fn mapping_and_scope_are_validated_and_bound_into_emit_context() {
    let fitted = model(&[("text", "next", 0)]);
    let frozen_target = target(&[("next", 0.0)]);
    let mut owner = SessionV1::new(config(PolicyV1::Clean)).unwrap();
    let frozen = context(&owner, &fitted, &frozen_target);
    for duplicate_modality in [true, false] {
        let mut invalid = mapping();
        if duplicate_modality {
            invalid[0].0 = invalid[1].0;
        } else {
            invalid[0].1 = invalid[1].1.clone();
        }
        assert!(matches!(
            FrozenMp1JointContextV1::new(
                &owner,
                &fitted,
                &frozen_target,
                state_binding(&owner),
                invalid,
                scope()
            ),
            Err(Mp1JointErrorV1::InvalidBinding(_))
        ));
    }
    let mut invalid_scope = scope();
    invalid_scope.reward_contract_digest = digest("wrong-contract");
    assert!(
        FrozenMp1JointContextV1::new(
            &owner,
            &fitted,
            &frozen_target,
            state_binding(&owner),
            mapping(),
            invalid_scope
        )
        .is_err()
    );
    for invalid in [
        Mp1StateBindingV1 {
            owner_context_digest: digest("stale-owner"),
            ..state_binding(&owner)
        },
        Mp1StateBindingV1 {
            encoding_digest: digest("other-encoder"),
            ..state_binding(&owner)
        },
    ] {
        assert!(matches!(
            FrozenMp1JointContextV1::new(
                &owner,
                &fitted,
                &frozen_target,
                invalid,
                mapping(),
                scope()
            ),
            Err(Mp1JointErrorV1::InvalidBinding("state context/encoding"))
        ));
    }
    let mut renamed = mapping();
    renamed[0].1 = id("different-video");
    let changed = FrozenMp1JointContextV1::new(
        &owner,
        &fitted,
        &frozen_target,
        state_binding(&owner),
        renamed,
        scope(),
    )
    .unwrap();
    assert_ne!(frozen.digest(), changed.digest());
    let before = owner.clone();
    assert!(matches!(
        choose_mp1_joint_v1(
            &mut owner,
            &changed,
            emit(&frozen, /*value*/ 0.0),
            &control()
        ),
        Err(Mp1JointErrorV1::EmitMismatch(_))
    ));
    assert_eq!(owner, before);
}

#[test]
fn missing_eligible_support_or_continuation_rejects_the_entire_decision() {
    let frozen_target = target(&[("next", 0.0)]);
    for missing_continuation in [false, true] {
        let mut rows = vec![
            ("text", "next", 0),
            ("audio", "next", 0),
            ("image", "next", 0),
        ];
        if missing_continuation {
            rows.push(("video", "missing", 0));
        }
        let fitted = model(&rows);
        let mut owner = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
        let frozen = context(&owner, &fitted, &frozen_target);
        let before = owner.clone();
        let expected = if missing_continuation {
            JointActionTableError::Entropic(JointEntropicError::MissingContinuation(
                "missing".to_owned(),
            ))
        } else {
            JointActionTableError::WorldModel(WorldModelError::UnsupportedStateAction)
        };
        assert_eq!(
            choose_mp1_joint_v1(
                &mut owner,
                &frozen,
                emit(&frozen, /*value*/ 1.0),
                &control()
            ),
            Err(Mp1JointErrorV1::Joint(expected))
        );
        assert_eq!(owner, before);
    }
}

#[test]
fn clean_and_committed_support_preserve_decoder_reserve_and_real_acknowledgments() {
    let fitted = model(&[("image", "next", 0)]);
    let frozen_target = target(&[("next", 0.0)]);
    for policy in [
        PolicyV1::Clean,
        PolicyV1::Committed(vec![ModalityV1::Image; 2]),
    ] {
        let mut owner = SessionV1::new(config(policy.clone())).unwrap();
        let refinements = if policy == PolicyV1::Clean { 0 } else { 2 };
        for depth in 0..=refinements {
            let frozen = context(&owner, &fitted, &frozen_target);
            let result = choose_mp1_joint_v1(
                &mut owner,
                &frozen,
                emit(&frozen, /*value*/ 2.0),
                &control(),
            )
            .unwrap();
            let after = result.after;
            if depth < refinements {
                assert_eq!(result.selected.action, ActionV1::Refine(ModalityV1::Image));
                assert_eq!(result.refinement_table.unwrap().estimates().len(), 1);
                assert!(after.remaining_macs >= 330_240);
                let pending = owner.clone();
                assert!(
                    FrozenMp1JointContextV1::new(
                        &owner,
                        &fitted,
                        &frozen_target,
                        state_binding(&owner),
                        mapping(),
                        scope()
                    )
                    .is_err()
                );
                assert_eq!(
                    owner.confirm_refinement(
                        after.session_id,
                        after.version,
                        ModalityV1::Audio,
                        after.latent_digests
                    ),
                    Err(PortfolioError::ActionMismatch)
                );
                assert_eq!(owner, pending);
                let mut hashes = after.latent_digests;
                hashes[2] = digest(&format!("actual-image-{depth}"));
                owner
                    .confirm_refinement(after.session_id, after.version, ModalityV1::Image, hashes)
                    .unwrap();
                let ready = owner.clone();
                assert_eq!(
                    choose_mp1_joint_v1(
                        &mut owner,
                        &frozen,
                        emit(&frozen, /*value*/ 2.0),
                        &control()
                    ),
                    Err(Mp1JointErrorV1::SnapshotMismatch)
                );
                assert_eq!(owner, ready);
            } else {
                assert_eq!(
                    (result.selected.action, result.refinement_table),
                    (ActionV1::Emit, None)
                );
                assert_eq!(after.remaining_macs, (2 - refinements) * 8_704);
                owner
                    .confirm_emission(
                        after.session_id,
                        after.version,
                        after.joint_digest(),
                        [digest("output"); 4],
                    )
                    .unwrap();
                assert_eq!(owner.snapshot().phase, PhaseV1::Sealed);
            }
        }
    }
}

#[test]
fn whole_table_budget_and_cancellation_fail_before_owner_mutation() {
    let fitted = model(&[
        ("text", "next", 0),
        ("audio", "next", 0),
        ("image", "next", 0),
        ("video", "next", 0),
    ]);
    let frozen_target = target(&[("next", 0.0)]);
    let mut owner = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let frozen = context(&owner, &fitted, &frozen_target);
    let before = owner.clone();
    let (limited, cancellation) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 3,
    )
    .unwrap();
    assert_eq!(
        choose_mp1_joint_v1(&mut owner, &frozen, emit(&frozen, /*value*/ 0.0), &limited),
        Err(Mp1JointErrorV1::Joint(JointActionTableError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        )))
    );
    assert_eq!(owner, before);
    cancellation.cancel();
    assert_eq!(
        choose_mp1_joint_v1(&mut owner, &frozen, emit(&frozen, /*value*/ 0.0), &limited),
        Err(Mp1JointErrorV1::Work(WorkControlError::Cancelled))
    );
    assert_eq!(owner, before);
}
