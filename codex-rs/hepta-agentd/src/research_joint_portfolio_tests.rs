use super::*;
use codex_hepta_bellman_operator::JointEntropicError;
use codex_hepta_bellman_operator::WorldModelError;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_ndu::Mp1PhaseV1;
use codex_hepta_ndu::Mp1PolicyV1;
use codex_hepta_types::FixedQ32;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn config(policy: Mp1PolicyV1) -> Mp1ConfigV1 {
    Mp1ConfigV1 {
        session_id: 7,
        q_index: 2,
        q_digest: digest("q-profile"),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: ["text", "audio", "image", "video"].map(digest),
        policy,
    }
}

fn contract() -> ResearchPortfolioContractV1 {
    ResearchPortfolioContractV1 {
        objective_digest: digest("objective"),
        generator_digest: digest("generator"),
        units_digest: digest("units"),
        state_encoding_digest: digest("state-encoding"),
        reward_contract_digest: digest("net-node-reward"),
        actions: ResearchPortfolioActionsV1 {
            text: id("refine-text"),
            audio: id("refine-audio"),
            image: id("refine-image"),
            video: id("refine-video"),
        },
    }
}

fn model(omit_action: &str) -> JointWorldModelV1 {
    let half = FixedQ32::ONE.raw() / 2;
    let mut samples = Vec::new();
    for depth in 0..2 {
        for (action, rows) in [
            ("refine-text", [("low", -half), ("low", -half)]),
            ("refine-audio", [("low", -half), ("high", half)]),
            ("refine-image", [("low", half), ("high", -half)]),
            ("refine-video", [("low", -half), ("low", -half)]),
        ] {
            if action == omit_action {
                continue;
            }
            for (index, (successor, outcome)) in rows.into_iter().enumerate() {
                let source = format!("row-{depth}-{action}-{index}");
                samples.push(WorldModelSampleV1 {
                    sample_id: id(&source),
                    state_id: id(&format!("state-{depth}")),
                    action_id: id(action),
                    next_state_id: id(successor),
                    outcome: FixedQ32::from_raw(outcome),
                    evidence_digest: digest(&source),
                });
            }
        }
    }
    fit_joint_transition_model(id("joint-model"), digest("frozen-fixture-data"), samples).unwrap()
}

fn target(entries: &[(&str, f64)]) -> FrozenJointEntropicTargetV1 {
    FrozenJointEntropicTargetV1::new(
        id("target"),
        digest("net-node-reward"),
        /*eta*/ 1.0,
        entries
            .iter()
            .map(|(state, value)| (id(state), *value))
            .collect(),
    )
    .unwrap()
}

fn emit(owner: &ResearchJointPortfolioV1) -> ResearchPortfolioEmitV1 {
    let snapshot = owner.snapshot();
    ResearchPortfolioEmitV1 {
        context: ResearchPortfolioContextV1 {
            snapshot,
            state_id: id(&format!("state-{}", snapshot.total_refinements())),
            binding_digest: owner.binding_digest(),
        },
        value_f64: -0.2,
        source_digest: digest("fixture terminal evaluator"),
    }
}

fn adaptive(
    model: &JointWorldModelV1,
    target: &FrozenJointEntropicTargetV1,
) -> ResearchJointPortfolioV1 {
    ResearchJointPortfolioV1::new(config(Mp1PolicyV1::Adaptive), contract(), model, target).unwrap()
}

#[test]
fn native_joint_values_drive_two_real_fixture_steps_then_reserved_four_output_delivery() {
    let model = model("");
    let target = target(&[("low", -0.5), ("high", 0.5)]);
    let mut owner = adaptive(&model, &target);
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 24,
    )
    .unwrap();
    let mut fixture_latent = [0_i32; 4];
    for depth in 1..=2 {
        let decision = owner
            .decide(emit(&owner), &model, &target, &control)
            .unwrap();
        assert_eq!(
            decision.selected.action,
            Mp1ActionV1::Refine(Mp1ModalityV1::Image)
        );
        assert_eq!(decision.selected.value, 0.0);
        assert_eq!(decision.selected.cost_macs, 8_704);
        assert_eq!(
            decision.after.phase,
            Mp1PhaseV1::AwaitRefinement(Mp1ModalityV1::Image)
        );
        assert_eq!(decision.authority, AuthorityPosture::DENY_ALL);
        let pending = owner.snapshot();
        assert_eq!(
            owner.decide(emit(&owner), &model, &target, &control),
            Err(ResearchPortfolioError::Owner(
                Mp1PortfolioError::PendingExecution
            ))
        );
        assert_eq!(owner.snapshot(), pending);
        // A separately executed numeric fixture, never described as natural generation.
        fixture_latent[2] += 1;
        let mut latents = pending.latent_digests;
        latents[2] = Digest32::of_bytes(&fixture_latent[2].to_be_bytes());
        let ack = owner
            .confirm_refinement(
                pending,
                Mp1ModalityV1::Image,
                latents,
                digest("numeric fixture execution"),
            )
            .unwrap();
        assert_eq!(ack.after.counts, [0, 0, depth, 0]);
        assert_eq!(ack.after.remaining_macs, 347_648 - u64::from(depth) * 8_704);
    }
    // Depth two has no empirical support; only emitting is now eligible.
    let decision = owner
        .decide(emit(&owner), &model, &target, &control)
        .unwrap();
    assert_eq!(decision.selected.action, Mp1ActionV1::Emit);
    assert_eq!(decision.table, None);
    assert_eq!(decision.after.remaining_macs, 0);
    let outputs = std::array::from_fn(|index| {
        digest(&format!(
            "numeric fixture output {index}: {}",
            fixture_latent[index]
        ))
    });
    let pending = owner.snapshot();
    let ack = owner
        .confirm_emission(pending, outputs, digest("numeric fixture delivery"))
        .unwrap();
    assert_eq!(ack.after.phase, Mp1PhaseV1::Sealed);
    assert_eq!(owner.output_digests(), Some(outputs));
    assert_eq!(
        owner.confirm_emission(pending, outputs, digest("numeric fixture delivery")),
        Err(ResearchPortfolioError::BindingMismatch)
    );
}

#[test]
fn unsupported_eligible_action_and_missing_continuation_do_not_charge() {
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 24,
    )
    .unwrap();
    for (model, target, expected) in [
        (
            model("refine-video"),
            target(&[("low", -0.5), ("high", 0.5)]),
            ResearchPortfolioError::Table(JointActionTableError::WorldModel(
                WorldModelError::UnsupportedStateAction,
            )),
        ),
        (
            model(""),
            target(&[("low", -0.5)]),
            ResearchPortfolioError::Table(JointActionTableError::Entropic(
                JointEntropicError::MissingContinuation("high".into()),
            )),
        ),
    ] {
        let mut owner = adaptive(&model, &target);
        let before = owner.snapshot();
        assert_eq!(
            owner.decide(emit(&owner), &model, &target, &control),
            Err(expected)
        );
        assert_eq!(owner.snapshot(), before);
    }
}

#[test]
fn complete_table_budget_and_cancellation_fail_before_mutation() {
    let model = model("");
    let target = target(&[("low", -0.5), ("high", 0.5)]);
    let mut owner = adaptive(&model, &target);
    let before = owner.snapshot();
    let (limited, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 6,
    )
    .unwrap();
    assert_eq!(
        owner.decide(emit(&owner), &model, &target, &limited),
        Err(ResearchPortfolioError::Table(
            JointActionTableError::WorkControl(WorkControlError::OperationBudgetExceeded)
        ))
    );
    let (cancelled, cancellation) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 24,
    )
    .unwrap();
    cancellation.cancel();
    assert_eq!(
        owner.decide(emit(&owner), &model, &target, &cancelled),
        Err(ResearchPortfolioError::Work(WorkControlError::Cancelled))
    );
    assert_eq!(owner.snapshot(), before);
}

#[test]
fn context_model_target_and_emit_mismatches_leave_snapshot_unchanged() {
    let model = model("");
    let target = target(&[("low", -0.5), ("high", 0.5)]);
    let mut owner = adaptive(&model, &target);
    let before = owner.snapshot();
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 24,
    )
    .unwrap();
    for field in 0..6 {
        let mut supplied = emit(&owner);
        match field {
            0 => supplied.context.snapshot.remaining_macs += 1,
            1 => supplied.context.snapshot.counts[0] += 1,
            2 => supplied.context.snapshot.latent_digests[0] = digest("wrong-latent"),
            3 => supplied.context.snapshot.session_id += 1,
            4 => supplied.context.snapshot.version += 1,
            _ => supplied.context.binding_digest = digest("wrong-binding"),
        }
        assert_eq!(
            owner.decide(supplied, &model, &target, &control),
            Err(ResearchPortfolioError::BindingMismatch)
        );
        assert_eq!(owner.snapshot(), before);
    }
    let changed_target = self::target(&[("low", -0.4), ("high", 0.5)]);
    let changed_model = self::model("refine-video");
    assert_eq!(
        owner.decide(emit(&owner), &model, &changed_target, &control),
        Err(ResearchPortfolioError::BindingMismatch)
    );
    assert_eq!(
        owner.decide(emit(&owner), &changed_model, &target, &control),
        Err(ResearchPortfolioError::BindingMismatch)
    );
    for value in [f64::NAN, f64::INFINITY] {
        let mut supplied = emit(&owner);
        supplied.value_f64 = value;
        assert_eq!(
            owner.decide(supplied, &model, &target, &control),
            Err(ResearchPortfolioError::InvalidEmit)
        );
    }
    let mut supplied = emit(&owner);
    supplied.source_digest = Digest32::ZERO;
    assert_eq!(
        owner.decide(supplied, &model, &target, &control),
        Err(ResearchPortfolioError::InvalidEmit)
    );
    assert_eq!(owner.snapshot(), before);
}

#[test]
fn real_ack_rejects_other_modality_mutation_or_missing_execution_source() {
    let model = model("");
    let target = target(&[("low", -0.5), ("high", 0.5)]);
    let mut owner = adaptive(&model, &target);
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 24,
    )
    .unwrap();
    owner
        .decide(emit(&owner), &model, &target, &control)
        .unwrap();
    let before = owner.snapshot();
    assert_eq!(
        owner.confirm_refinement(
            before,
            Mp1ModalityV1::Image,
            before.latent_digests,
            Digest32::ZERO
        ),
        Err(ResearchPortfolioError::MissingExecutionSource)
    );
    let mut latents = before.latent_digests;
    latents[1] = digest("unrelated-audio-latent");
    assert_eq!(
        owner.confirm_refinement(before, Mp1ModalityV1::Image, latents, digest("execution")),
        Err(ResearchPortfolioError::Owner(
            Mp1PortfolioError::UnrelatedLatentChanged
        ))
    );
    assert_eq!(owner.snapshot(), before);
}

#[test]
fn clean_policy_needs_no_counterfactual_refinement_support() {
    let model = model("refine-video");
    let target = target(&[("low", -0.5)]);
    let mut owner =
        ResearchJointPortfolioV1::new(config(Mp1PolicyV1::Clean), contract(), &model, &target)
            .unwrap();
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 1,
    )
    .unwrap();
    let decision = owner
        .decide(emit(&owner), &model, &target, &control)
        .unwrap();
    assert_eq!(decision.selected.action, Mp1ActionV1::Emit);
    assert_eq!(decision.table, None);
    assert_eq!(decision.after.remaining_macs, 17_408);
}

#[test]
fn immutable_binding_rejects_reward_contract_and_action_aliases() {
    let model = model("");
    let target = target(&[("low", -0.5), ("high", 0.5)]);
    let mut wrong_contract = contract();
    wrong_contract.reward_contract_digest = digest("other-reward");
    assert!(matches!(
        ResearchJointPortfolioV1::new(
            config(Mp1PolicyV1::Adaptive),
            wrong_contract,
            &model,
            &target,
        ),
        Err(ResearchPortfolioError::BindingMismatch)
    ));
    let mut aliased = contract();
    aliased.actions.image = aliased.actions.audio.clone();
    assert!(matches!(
        ResearchJointPortfolioV1::new(config(Mp1PolicyV1::Adaptive), aliased, &model, &target,),
        Err(ResearchPortfolioError::DuplicateAction)
    ));
}
