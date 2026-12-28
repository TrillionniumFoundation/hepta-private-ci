use codex_hepta_bellman_operator::JointEntropicError;
use codex_hepta_bellman_operator::WorldModelError;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::evaluate_joint_entropic_controlled_v1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use super::*;
use crate::modality_portfolio::ConfigV1;
use crate::modality_portfolio::PhaseV1;
use crate::modality_portfolio::PolicyV1;

const MODALITIES: [ModalityV1; 4] = [
    ModalityV1::Text,
    ModalityV1::Audio,
    ModalityV1::Image,
    ModalityV1::Video,
];

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn context() -> Digest32 {
    digest("generator-context")
}

fn state_id(owner: &SessionV1) -> StableId {
    joint_portfolio_state_id_v1(owner, context()).unwrap()
}

fn config(policy: PolicyV1) -> ConfigV1 {
    ConfigV1 {
        session_id: 7,
        q_index: 2,
        q_digest: digest("objective"),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: ["text", "audio", "image", "video"].map(digest),
        policy,
    }
}

fn target(shift: f64) -> FrozenJointEntropicTargetV1 {
    FrozenJointEntropicTargetV1::new(
        id("frozen-target"),
        digest("net-outcome-contract"),
        /*eta*/ 1.0,
        vec![
            (id("low"), -0.5 + shift),
            (id("high"), 0.5 + shift),
            (id("image"), -0.1 + shift),
            (id("video"), -0.3 + shift),
        ],
    )
    .unwrap()
}

// Text and audio have identical marginal reward and continuation distributions.
// Only their pairing differs: text has totals +/-1; audio always totals zero.
fn append_samples(
    rows: &mut Vec<WorldModelSampleV1>,
    owner: &SessionV1,
    modalities: &[ModalityV1],
) {
    let half = FixedQ32::ONE.raw() / 2;
    for (modality, next_state, outcome) in [
        (ModalityV1::Text, "low", -half),
        (ModalityV1::Text, "high", half),
        (ModalityV1::Audio, "low", half),
        (ModalityV1::Audio, "high", -half),
        (ModalityV1::Image, "image", 0),
        (ModalityV1::Video, "video", 0),
    ] {
        if modalities.contains(&modality) {
            let index = rows.len();
            rows.push(WorldModelSampleV1 {
                sample_id: id(&format!("sample-{index}")),
                state_id: state_id(owner),
                action_id: joint_portfolio_refine_id_v1(modality).unwrap(),
                next_state_id: id(next_state),
                outcome: FixedQ32::from_raw(outcome),
                evidence_digest: digest(&format!("evidence-{index}")),
            });
        }
    }
}

fn model(owner: &SessionV1, modalities: &[ModalityV1]) -> JointWorldModelV1 {
    let mut rows = Vec::new();
    append_samples(&mut rows, owner, modalities);
    fit_joint_transition_model(id("joint-model"), digest("dataset"), rows).unwrap()
}

fn valuator(
    model: JointWorldModelV1,
    target: FrozenJointEntropicTargetV1,
) -> JointPortfolioValuatorV1 {
    JointPortfolioValuatorV1::new(
        model,
        target,
        /*objective_index*/ 2,
        digest("objective"),
    )
    .unwrap()
}

fn emission(owner: &SessionV1, value: f64) -> PortfolioEmitValueV1 {
    PortfolioEmitValueV1 {
        snapshot: owner.snapshot(),
        generation_context: context(),
        value,
        source_digest: digest("observed-emission-source"),
        contract_digest: digest("net-outcome-contract"),
        target_digest: target(/*shift*/ 0.0).digest(),
    }
}

fn control(units: u64) -> WorkControlV1 {
    WorkControlV1::new(/*max_duration_millis*/ 60_000, units)
        .unwrap()
        .0
}

fn confirm(owner: &mut SessionV1, modality: ModalityV1, changed: Digest32) {
    let snapshot = owner.snapshot();
    let mut hashes = snapshot.latent_digests;
    hashes[modality as usize] = changed;
    owner
        .confirm_refinement(snapshot.session_id, snapshot.version, modality, hashes)
        .unwrap();
}

fn force_refinement(owner: &mut SessionV1, modality: ModalityV1, changed: Digest32) {
    let snapshot = owner.snapshot();
    let values = owner.action_specs().unwrap().map(|spec| ActionValueV1 {
        action: spec.action,
        value: if spec.action == ActionV1::Refine(modality) {
            1.0
        } else {
            0.0
        },
        cost_macs: spec.cost_macs,
    });
    owner
        .choose(
            snapshot.session_id,
            snapshot.version,
            snapshot.joint_digest(),
            &values,
        )
        .unwrap();
    confirm(owner, modality, changed);
}

#[test]
fn joint_pairing_selects_audio_and_binds_estimation_to_pending_execution() {
    let mut owner = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let before = owner.snapshot();
    let fitted = model(&owner, &MODALITIES);
    let frozen = target(/*shift*/ 0.0);
    let expected_model = fitted.digest();
    let expected_target = frozen.digest();
    let expected_state = state_id(&owner);
    let adapter = valuator(fitted, frozen);
    let emit = emission(&owner, /*value*/ -0.2);
    let record = adapter
        .choose(&mut owner, emit.clone(), &control(/*units*/ 18))
        .unwrap();
    let table = record.refinements.as_ref().unwrap();
    assert_eq!(table.estimates().len(), 4);
    assert_eq!(table.structural_work_units(), 18);
    for (estimate, expected) in
        table
            .estimates()
            .iter()
            .zip([-1.0_f64.cosh().ln(), 0.0, -0.1, -0.3])
    {
        assert!((estimate.value_f64 - expected).abs() < 1e-14);
        assert_eq!(estimate.source.state_id, expected_state);
        assert_eq!(estimate.source.model_digest, expected_model);
        assert_eq!(estimate.target_digest, expected_target);
        assert_eq!(estimate.population_error_bound, None);
    }
    assert_eq!(
        record.selected,
        ActionValueV1 {
            action: ActionV1::Refine(ModalityV1::Audio),
            value: 0.0,
            cost_macs: 8_704,
        }
    );
    let expected_after = SnapshotV1 {
        version: 1,
        remaining_macs: 338_944,
        counts: [0, 1, 0, 0],
        phase: PhaseV1::AwaitRefinement(ModalityV1::Audio),
        ..before
    };
    assert_eq!(record.before, before);
    assert_eq!(record.after, expected_after);
    assert_eq!(owner.snapshot(), expected_after);
    assert_eq!(record.state_id, expected_state);
    assert_eq!(record.model_digest, expected_model);
    assert_eq!(record.target_digest, expected_target);
    assert_eq!(record.emission, emit);
    assert_eq!(record.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        joint_portfolio_state_id_v1(&owner, context()),
        Err(PortfolioError::PendingExecution)
    );
    let pending = owner.clone();
    let next_emit = emission(&owner, /*value*/ -0.2);
    assert_eq!(
        adapter.choose(&mut owner, next_emit, &control(/*units*/ 18)),
        Err(JointPortfolioError::Owner(PortfolioError::PendingExecution))
    );
    assert_eq!(owner, pending);
}

#[test]
fn whole_table_budget_is_enforced_even_when_individual_actions_fit() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let fitted = model(&base, &MODALITIES);
    let frozen = target(/*shift*/ 0.0);
    for modality in MODALITIES {
        evaluate_joint_entropic_controlled_v1(
            &fitted,
            &state_id(&base),
            &joint_portfolio_refine_id_v1(modality).unwrap(),
            &frozen,
            &control(/*units*/ 6),
        )
        .unwrap();
    }
    let adapter = valuator(fitted, frozen);
    let mut owner = base.clone();
    assert_eq!(
        adapter.choose(
            &mut owner,
            emission(&base, /*value*/ -0.2),
            &control(/*units*/ 6)
        ),
        Err(JointPortfolioError::Estimation(
            JointActionTableError::WorkControl(WorkControlError::OperationBudgetExceeded)
        ))
    );
    assert_eq!(owner, base);
}

#[test]
fn unsupported_eligible_action_cannot_be_replaced_with_zero() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let fitted = model(&base, &MODALITIES[..3]);
    let frozen = target(/*shift*/ -2.0);
    for modality in &MODALITIES[..3] {
        let value = evaluate_joint_entropic_controlled_v1(
            &fitted,
            &state_id(&base),
            &joint_portfolio_refine_id_v1(*modality).unwrap(),
            &frozen,
            &control(/*units*/ 6),
        )
        .unwrap()
        .value_f64;
        assert!(value < -1.0);
    }
    let mut supplied = emission(&base, /*value*/ -0.2);
    supplied.target_digest = frozen.digest();
    let adapter = valuator(fitted, frozen);
    let mut owner = base.clone();
    assert_eq!(
        adapter.choose(&mut owner, supplied, &control(/*units*/ 18)),
        Err(JointPortfolioError::Estimation(
            JointActionTableError::WorldModel(WorldModelError::UnsupportedStateAction)
        ))
    );
    assert_eq!(owner, base);
}

#[test]
fn missing_continuation_and_cancellation_preserve_the_entire_owner() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let fitted = model(&base, &MODALITIES);
    let incomplete = FrozenJointEntropicTargetV1::new(
        id("incomplete-target"),
        digest("net-outcome-contract"),
        /*eta*/ 1.0,
        vec![(id("low"), -0.5), (id("high"), 0.5), (id("image"), -0.1)],
    )
    .unwrap();
    let mut supplied = emission(&base, /*value*/ -0.2);
    supplied.target_digest = incomplete.digest();
    let mut owner = base.clone();
    assert_eq!(
        valuator(fitted.clone(), incomplete).choose(&mut owner, supplied, &control(/*units*/ 18)),
        Err(JointPortfolioError::Estimation(
            JointActionTableError::Entropic(JointEntropicError::MissingContinuation(
                "video".to_string()
            ))
        ))
    );
    assert_eq!(owner, base);
    let (cancelled, cancellation) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 18,
    )
    .unwrap();
    cancellation.cancel();
    assert_eq!(
        valuator(fitted, target(/*shift*/ 0.0)).choose(
            &mut owner,
            emission(&base, /*value*/ -0.2),
            &cancelled
        ),
        Err(JointPortfolioError::WorkControl(
            WorkControlError::Cancelled
        ))
    );
    assert_eq!(owner, base);
}

#[test]
fn emission_validation_preserves_the_entire_owner() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let adapter = valuator(model(&base, &MODALITIES), target(/*shift*/ 0.0));
    let mut cases = Vec::new();
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        cases.push((emission(&base, value), JointPortfolioError::InvalidEmission));
    }
    let mut empty_source = emission(&base, /*value*/ -0.2);
    empty_source.source_digest = Digest32::ZERO;
    cases.push((empty_source, JointPortfolioError::InvalidEmission));
    let mut wrong_contract = emission(&base, /*value*/ -0.2);
    wrong_contract.contract_digest = digest("different-units-or-cost-contract");
    cases.push((wrong_contract, JointPortfolioError::ContractMismatch));
    let mut wrong_target = emission(&base, /*value*/ -0.2);
    wrong_target.target_digest = target(/*shift*/ 0.25).digest();
    cases.push((wrong_target, JointPortfolioError::EmissionTargetMismatch));
    let mut wrong_risk = emission(&base, /*value*/ -0.2);
    wrong_risk.target_digest = FrozenJointEntropicTargetV1::new(
        id("frozen-target"),
        digest("net-outcome-contract"),
        /*eta*/ 2.0,
        vec![
            (id("low"), -0.5),
            (id("high"), 0.5),
            (id("image"), -0.1),
            (id("video"), -0.3),
        ],
    )
    .unwrap()
    .digest();
    cases.push((wrong_risk, JointPortfolioError::EmissionTargetMismatch));
    let mut empty_context = emission(&base, /*value*/ -0.2);
    empty_context.generation_context = Digest32::ZERO;
    cases.push((
        empty_context,
        JointPortfolioError::Owner(PortfolioError::InvalidConfiguration),
    ));
    for (supplied, expected) in cases {
        let mut owner = base.clone();
        assert_eq!(
            adapter.choose(&mut owner, supplied, &control(/*units*/ 18)),
            Err(expected)
        );
        assert_eq!(owner, base);
    }
    let initial = base.snapshot();
    let stale_snapshots = [
        SnapshotV1 {
            session_id: 99,
            ..initial
        },
        SnapshotV1 {
            version: 1,
            ..initial
        },
        SnapshotV1 {
            remaining_macs: initial.remaining_macs - 1,
            ..initial
        },
        SnapshotV1 {
            counts: [1, 0, 0, 0],
            ..initial
        },
        SnapshotV1 {
            latent_digests: [digest("different-latent"); 4],
            ..initial
        },
        SnapshotV1 {
            phase: PhaseV1::AwaitOutputs,
            ..initial
        },
    ];
    for snapshot in stale_snapshots {
        let mut owner = base.clone();
        let mut supplied = emission(&base, /*value*/ -0.2);
        supplied.snapshot = snapshot;
        assert_eq!(
            adapter.choose(&mut owner, supplied, &control(/*units*/ 18)),
            Err(JointPortfolioError::SnapshotMismatch)
        );
        assert_eq!(owner, base);
    }
}

#[test]
fn objective_mismatch_and_unseen_context_preserve_the_entire_owner() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let adapter = valuator(model(&base, &MODALITIES), target(/*shift*/ 0.0));
    for changed_config in [
        ConfigV1 {
            q_index: 3,
            ..config(PolicyV1::Adaptive)
        },
        ConfigV1 {
            q_digest: digest("different-objective"),
            ..config(PolicyV1::Adaptive)
        },
    ] {
        let mut owner = SessionV1::new(changed_config).unwrap();
        let before = owner.clone();
        let supplied = emission(&owner, /*value*/ -0.2);
        assert_eq!(
            adapter.choose(&mut owner, supplied, &control(/*units*/ 18)),
            Err(JointPortfolioError::ObjectiveMismatch)
        );
        assert_eq!(owner, before);
    }
    let mut owner = base.clone();
    let mut supplied = emission(&base, /*value*/ -0.2);
    supplied.generation_context = digest("changed-generator-conditioning-cache-or-noise");
    assert_eq!(
        adapter.choose(&mut owner, supplied, &control(/*units*/ 18)),
        Err(JointPortfolioError::Estimation(
            JointActionTableError::WorldModel(WorldModelError::UnsupportedStateAction)
        ))
    );
    assert_eq!(owner, base);
}

#[test]
fn committed_and_clean_policies_estimate_only_their_legal_actions() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let adapter = valuator(model(&base, &[ModalityV1::Audio]), target(/*shift*/ 0.0));
    for policy in [PolicyV1::Clean, PolicyV1::Committed(Vec::new())] {
        let mut owner = SessionV1::new(config(policy)).unwrap();
        let supplied = emission(&owner, /*value*/ -9.0);
        let record = adapter
            .choose(&mut owner, supplied, &control(/*units*/ 1))
            .unwrap();
        assert_eq!(record.refinements, None);
        assert_eq!(record.selected.action, ActionV1::Emit);
        assert_eq!(owner.snapshot().remaining_macs, 17_408);
    }
    let mut owner = SessionV1::new(config(PolicyV1::Committed(vec![ModalityV1::Audio]))).unwrap();
    let adapter = valuator(model(&owner, &[ModalityV1::Audio]), target(/*shift*/ 0.0));
    let supplied = emission(&owner, /*value*/ 9.0);
    let record = adapter
        .choose(&mut owner, supplied, &control(/*units*/ 6))
        .unwrap();
    assert_eq!(record.selected.action, ActionV1::Refine(ModalityV1::Audio));
    let table = record.refinements.unwrap();
    assert_eq!(table.estimates().len(), 1);
    assert_eq!(table.structural_work_units(), 6);
    confirm(
        &mut owner,
        ModalityV1::Audio,
        digest("actual-audio-feedback"),
    );
    let supplied = emission(&owner, /*value*/ -9.0);
    let record = adapter
        .choose(&mut owner, supplied, &control(/*units*/ 1))
        .unwrap();
    assert_eq!(record.refinements, None);
    assert_eq!(record.selected.action, ActionV1::Emit);
    assert_eq!(owner.snapshot().remaining_macs, 8_704);
}

#[test]
fn two_acknowledged_updates_then_four_outputs_exhaust_reserve_and_seal() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let first_feedback = digest("actual-audio-step-1");
    let second_feedback = digest("actual-audio-step-2");
    let mut second_state = base.clone();
    force_refinement(&mut second_state, ModalityV1::Audio, first_feedback);
    let mut rows = Vec::new();
    append_samples(&mut rows, &base, &MODALITIES);
    append_samples(&mut rows, &second_state, &MODALITIES);
    let fitted =
        fit_joint_transition_model(id("two-stage-model"), digest("two-stage-data"), rows).unwrap();
    let adapter = valuator(fitted, target(/*shift*/ 0.0));
    let mut owner = base.clone();
    for (index, feedback) in [first_feedback, second_feedback].into_iter().enumerate() {
        let supplied = emission(&owner, /*value*/ -0.2);
        let decision = adapter
            .choose(&mut owner, supplied, &control(/*units*/ 18))
            .unwrap();
        assert_eq!(
            decision.selected.action,
            ActionV1::Refine(ModalityV1::Audio)
        );
        assert_eq!(owner.snapshot().counts, [0, (index + 1) as u16, 0, 0]);
        confirm(&mut owner, ModalityV1::Audio, feedback);
        assert_eq!(owner.snapshot().phase, PhaseV1::Ready);
        if index == 0 {
            assert_eq!(owner, second_state);
        }
    }
    // This terminal ready state is not in the model. Only emission is legal.
    let supplied = emission(&owner, /*value*/ -0.2);
    let decision = adapter
        .choose(&mut owner, supplied, &control(/*units*/ 1))
        .unwrap();
    assert_eq!(decision.selected.action, ActionV1::Emit);
    assert_eq!(decision.refinements, None);
    assert_eq!(owner.snapshot().remaining_macs, 0);
    assert_eq!(owner.snapshot().counts, [0, 2, 0, 0]);
    assert_eq!(owner.snapshot().phase, PhaseV1::AwaitOutputs);
    let before_ack = owner.clone();
    let snapshot = owner.snapshot();
    assert_eq!(
        owner.confirm_emission(
            snapshot.session_id,
            snapshot.version,
            snapshot.joint_digest(),
            [Digest32::ZERO; 4]
        ),
        Err(PortfolioError::InvalidOutputs)
    );
    assert_eq!(owner, before_ack);
    let outputs = [
        "text-output",
        "audio-output",
        "image-output",
        "video-output",
    ]
    .map(digest);
    owner
        .confirm_emission(
            snapshot.session_id,
            snapshot.version,
            snapshot.joint_digest(),
            outputs,
        )
        .unwrap();
    assert_eq!(owner.output_digests(), Some(outputs));
    assert_eq!(owner.snapshot().phase, PhaseV1::Sealed);
    let sealed = owner.clone();
    let supplied = emission(&owner, /*value*/ -0.2);
    assert_eq!(
        adapter.choose(&mut owner, supplied, &control(/*units*/ 18)),
        Err(JointPortfolioError::Owner(PortfolioError::Sealed))
    );
    assert_eq!(owner, sealed);
}

#[test]
fn exact_state_reuses_sessions_and_distinguishes_context_latents_budget_counts_and_objective() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let original = state_id(&base);
    let mut another_session = SessionV1::new(ConfigV1 {
        session_id: 99,
        ..config(PolicyV1::Adaptive)
    })
    .unwrap();
    assert_eq!(state_id(&another_session), original);
    let adapter = valuator(model(&base, &MODALITIES), target(/*shift*/ 0.0));
    let saved = another_session.clone();
    assert_eq!(
        adapter.choose(
            &mut another_session,
            emission(&base, /*value*/ -0.2),
            &control(/*units*/ 18)
        ),
        Err(JointPortfolioError::SnapshotMismatch)
    );
    assert_eq!(another_session, saved);
    let supplied = emission(&another_session, /*value*/ -0.2);
    let record = adapter
        .choose(&mut another_session, supplied, &control(/*units*/ 18))
        .unwrap();
    assert_eq!(record.state_id, original);
    assert_eq!(record.after.session_id, 99);
    assert_eq!(record.selected.action, ActionV1::Refine(ModalityV1::Audio));

    for changed_config in [
        ConfigV1 {
            q_index: 3,
            ..config(PolicyV1::Adaptive)
        },
        ConfigV1 {
            q_digest: digest("other-objective"),
            ..config(PolicyV1::Adaptive)
        },
        ConfigV1 {
            latent_digests: [digest("other-latent"); 4],
            ..config(PolicyV1::Adaptive)
        },
    ] {
        assert_ne!(state_id(&SessionV1::new(changed_config).unwrap()), original);
    }
    assert_ne!(
        joint_portfolio_state_id_v1(&base, digest("other-context")).unwrap(),
        original
    );
    assert_eq!(
        joint_portfolio_state_id_v1(&base, Digest32::ZERO),
        Err(PortfolioError::InvalidConfiguration)
    );

    let mut after_text = base.clone();
    let mut after_audio = base.clone();
    force_refinement(
        &mut after_text,
        ModalityV1::Text,
        base.snapshot().latent_digests[0],
    );
    force_refinement(
        &mut after_audio,
        ModalityV1::Audio,
        base.snapshot().latent_digests[1],
    );
    assert_eq!(
        after_text.snapshot().latent_digests,
        after_audio.snapshot().latent_digests
    );
    assert_eq!(
        after_text.snapshot().remaining_macs,
        after_audio.snapshot().remaining_macs
    );
    assert_ne!(after_text.snapshot().counts, after_audio.snapshot().counts);
    assert_ne!(state_id(&after_text), state_id(&after_audio));
    assert_ne!(state_id(&after_text), original);
    assert_ne!(state_id(&after_audio), original);
    let first_state = state_id(&after_audio);
    force_refinement(
        &mut after_audio,
        ModalityV1::Audio,
        base.snapshot().latent_digests[1],
    );
    assert_eq!(after_audio.snapshot().remaining_macs, 330_240);
    assert_ne!(state_id(&after_audio), first_state);
}

#[test]
fn distinct_future_policy_constraints_cannot_alias_the_same_state() {
    let policies = [
        PolicyV1::Adaptive,
        PolicyV1::Clean,
        PolicyV1::Committed(Vec::new()),
        PolicyV1::Committed(vec![ModalityV1::Audio]),
        PolicyV1::Committed(vec![ModalityV1::Audio, ModalityV1::Audio]),
        PolicyV1::Committed(vec![ModalityV1::Audio, ModalityV1::Text]),
    ];
    let states: Vec<_> = policies
        .into_iter()
        .map(|policy| state_id(&SessionV1::new(config(policy)).unwrap()))
        .collect();
    for (index, state) in states.iter().enumerate() {
        assert!(!states[..index].contains(state));
    }
    let mut first = SessionV1::new(config(PolicyV1::Committed(vec![
        ModalityV1::Audio,
        ModalityV1::Audio,
    ])))
    .unwrap();
    let mut second = SessionV1::new(config(PolicyV1::Committed(vec![
        ModalityV1::Audio,
        ModalityV1::Text,
    ])))
    .unwrap();
    let unchanged = first.snapshot().latent_digests[ModalityV1::Audio as usize];
    force_refinement(&mut first, ModalityV1::Audio, unchanged);
    force_refinement(&mut second, ModalityV1::Audio, unchanged);
    assert_eq!(first.snapshot(), second.snapshot());
    assert_ne!(state_id(&first), state_id(&second));
}

#[test]
fn emission_wins_the_zero_value_tie_after_complete_joint_evaluation() {
    let mut owner = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let adapter = valuator(model(&owner, &MODALITIES), target(/*shift*/ 0.0));
    let supplied = emission(&owner, /*value*/ 0.0);
    let record = adapter
        .choose(&mut owner, supplied, &control(/*units*/ 18))
        .unwrap();
    assert_eq!(record.refinements.unwrap().structural_work_units(), 18);
    assert_eq!(record.selected.action, ActionV1::Emit);
    assert_eq!(record.selected.value, 0.0);
    assert_eq!(owner.snapshot().remaining_macs, 17_408);
    assert_eq!(owner.snapshot().counts, [0; 4]);
    assert_eq!(owner.snapshot().phase, PhaseV1::AwaitOutputs);
}
