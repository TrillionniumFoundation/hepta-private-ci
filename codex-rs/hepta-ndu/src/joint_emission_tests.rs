use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1;
use codex_hepta_bellman_operator::JointActionTableError;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorldModelError;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::evaluate_joint_entropic_controlled_v1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use super::*;
use crate::joint_portfolio::PortfolioEmitValueV1;
use crate::modality_portfolio::ConfigV1;
use crate::modality_portfolio::ModalityV1;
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

fn contract() -> Digest32 {
    digest("joint-net-outcome-contract")
}

fn terminal() -> StableId {
    joint_portfolio_terminal_id_v1(contract()).unwrap()
}

fn context(owner: &SessionV1) -> PortfolioJointContextV1 {
    PortfolioJointContextV1 {
        snapshot: owner.snapshot(),
        generation_context: digest("frozen-generator-and-decoder-context"),
    }
}

fn config(policy: PolicyV1) -> ConfigV1 {
    ConfigV1 {
        session_id: 19,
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

fn target(terminal_value: Option<f64>) -> FrozenJointEntropicTargetV1 {
    let mut entries = vec![
        (id("text"), -0.2),
        (id("audio"), -0.3),
        (id("image"), -0.4),
        (id("video"), -0.5),
        (id("ordinary-zero"), 0.0),
    ];
    if let Some(value) = terminal_value {
        entries.push((terminal(), value));
    }
    FrozenJointEntropicTargetV1::new(id("frozen-target"), contract(), /*eta*/ 1.0, entries).unwrap()
}

fn stochastic_emit() -> Vec<(StableId, i64)> {
    vec![
        (terminal(), -FixedQ32::ONE.raw()),
        (terminal(), FixedQ32::ONE.raw()),
    ]
}

fn model(
    owner: &SessionV1,
    refinements: &[ModalityV1],
    emit: &[(StableId, i64)],
) -> JointWorldModelV1 {
    let state = joint_portfolio_state_id_v1(owner, context(owner).generation_context).unwrap();
    let mut rows = Vec::new();
    let mut append = |action: StableId, successor: StableId, outcome: i64| {
        let index = rows.len();
        rows.push(WorldModelSampleV1 {
            sample_id: id(&format!("sample-{index}")),
            state_id: state.clone(),
            action_id: action,
            next_state_id: successor,
            outcome: FixedQ32::from_raw(outcome),
            evidence_digest: digest(&format!("evidence-{index}")),
        });
    };
    for modality in refinements {
        let successor = match modality {
            ModalityV1::Text => "text",
            ModalityV1::Audio => "audio",
            ModalityV1::Image => "image",
            ModalityV1::Video => "video",
        };
        append(
            joint_portfolio_refine_id_v1(*modality).unwrap(),
            id(successor),
            /*outcome*/ 0,
        );
    }
    for (successor, outcome) in emit {
        append(
            joint_portfolio_emit_id_v1().unwrap(),
            successor.clone(),
            *outcome,
        );
    }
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

fn control(units: u64) -> WorkControlV1 {
    WorkControlV1::new(/*max_duration_millis*/ 60_000, units)
        .unwrap()
        .0
}

#[test]
fn stochastic_emit_ce_reverses_mean_based_stop_on_the_same_model_and_target() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let fitted = model(&base, &MODALITIES, &stochastic_emit());
    let frozen = target(/*terminal_value*/ Some(0.0));
    let model_digest = fitted.digest();
    let target_digest = frozen.digest();
    let adapter = valuator(fitted, frozen);
    let mut mean_owner = base.clone();
    let external = PortfolioEmitValueV1 {
        snapshot: base.snapshot(),
        generation_context: context(&base).generation_context,
        value: 0.0,
        source_digest: digest("declared-external-mean"),
        contract_digest: contract(),
        target_digest,
    };
    let mean_record = adapter
        .choose(&mut mean_owner, external, &control(/*units*/ 18))
        .unwrap();
    assert_eq!(mean_record.selected.action, ActionV1::Emit);

    let mut owner = base.clone();
    let record = adapter
        .choose_joint_emit(&mut owner, context(&base), &control(/*units*/ 18))
        .unwrap();
    assert_eq!(record.selected.action, ActionV1::Refine(ModalityV1::Text));
    assert!((record.selected.value + 0.2).abs() < 1e-14);
    assert_eq!(record.table.estimates().len(), 5);
    assert_eq!(record.table.structural_work_units(), 18);
    let emit = &record.table.estimates()[0];
    assert_eq!(emit.source.action_id, joint_portfolio_emit_id_v1().unwrap());
    assert_eq!(emit.source.atoms.len(), 2);
    assert!((emit.value_f64 + 1.0_f64.cosh().ln()).abs() < 1e-14);
    assert!(
        emit.source
            .atoms
            .iter()
            .all(|atom| atom.next_state_id == terminal())
    );
    for estimate in record.table.estimates() {
        assert_eq!(estimate.source.model_digest, model_digest);
        assert_eq!(estimate.target_digest, target_digest);
        assert_eq!(estimate.contract_digest, contract());
        assert_eq!(estimate.source.state_id, record.state_id);
        assert_eq!(estimate.numerical_error_bound, None);
        assert_eq!(estimate.population_error_bound, None);
    }
    assert_eq!(record.model_digest, model_digest);
    assert_eq!(record.target_digest, target_digest);
    assert_eq!(record.terminal_state_id, terminal());
    assert_eq!(record.generation_context, context(&base).generation_context);
    assert_eq!(record.before, base.snapshot());
    assert_eq!(record.after, owner.snapshot());
    assert_eq!(
        record.after.phase,
        PhaseV1::AwaitRefinement(ModalityV1::Text)
    );
    assert_eq!(record.after.remaining_macs, 338_944);
    assert_eq!(record.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn missing_emit_support_cannot_be_replaced_by_a_zero_stop_value() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let adapter = valuator(
        model(&base, &MODALITIES, &[]),
        target(/*terminal_value*/ Some(0.0)),
    );
    let mut owner = base.clone();
    assert_eq!(
        adapter.choose_joint_emit(&mut owner, context(&base), &control(/*units*/ 18)),
        Err(JointEmissionError::Portfolio(
            JointPortfolioError::Estimation(JointActionTableError::WorldModel(
                WorldModelError::UnsupportedStateAction
            ),)
        )),
    );
    assert_eq!(owner, base);
}

#[test]
fn missing_and_nonzero_terminal_values_reject_before_any_owner_mutation() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let fitted = model(&base, &MODALITIES, &stochastic_emit());
    for (frozen, expected) in [
        (
            target(/*terminal_value*/ None),
            JointEmissionError::MissingTerminalContinuation(terminal()),
        ),
        (
            target(/*terminal_value*/ Some(0.5)),
            JointEmissionError::NonzeroTerminalContinuation {
                terminal_state_id: terminal(),
                value: 0.5,
            },
        ),
    ] {
        let mut owner = base.clone();
        assert_eq!(
            valuator(fitted.clone(), frozen).choose_joint_emit(
                &mut owner,
                context(&base),
                &control(/*units*/ 18),
            ),
            Err(expected)
        );
        assert_eq!(owner, base);
    }
}

#[test]
fn every_emit_atom_requires_the_dedicated_terminal_even_if_other_values_are_zero() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let emit = vec![
        (terminal(), -FixedQ32::ONE.raw()),
        (id("ordinary-zero"), FixedQ32::ONE.raw()),
    ];
    let adapter = valuator(
        model(&base, &MODALITIES, &emit),
        target(/*terminal_value*/ Some(0.0)),
    );
    let mut owner = base.clone();
    assert_eq!(
        adapter.choose_joint_emit(&mut owner, context(&base), &control(/*units*/ 18)),
        Err(JointEmissionError::UnexpectedEmitSuccessor {
            expected: terminal(),
            actual: id("ordinary-zero"),
        })
    );
    assert_eq!(owner, base);
}

#[test]
fn whole_table_work_includes_emit_and_cancellation_preserves_the_entire_owner() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let fitted = model(&base, &MODALITIES, &stochastic_emit());
    let frozen = target(/*terminal_value*/ Some(0.0));
    let state = joint_portfolio_state_id_v1(&base, context(&base).generation_context).unwrap();
    let mut actions = vec![joint_portfolio_emit_id_v1().unwrap()];
    actions.extend(MODALITIES.map(|modality| joint_portfolio_refine_id_v1(modality).unwrap()));
    for action in actions {
        evaluate_joint_entropic_controlled_v1(
            &fitted,
            &state,
            &action,
            &frozen,
            &control(/*units*/ 6),
        )
        .unwrap();
    }
    let adapter = valuator(fitted, frozen);
    let mut owner = base.clone();
    assert_eq!(
        adapter.choose_joint_emit(&mut owner, context(&base), &control(/*units*/ 12)),
        Err(JointEmissionError::Portfolio(
            JointPortfolioError::Estimation(JointActionTableError::WorkControl(
                WorkControlError::OperationBudgetExceeded
            ),)
        ))
    );
    assert_eq!(owner, base);
    let (cancelled, cancellation) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 18,
    )
    .unwrap();
    cancellation.cancel();
    assert_eq!(
        adapter.choose_joint_emit(&mut owner, context(&base), &cancelled),
        Err(JointEmissionError::Portfolio(
            JointPortfolioError::WorkControl(WorkControlError::Cancelled,)
        ))
    );
    assert_eq!(owner, base);
}

#[test]
fn clean_emit_is_estimated_but_only_actual_outputs_acknowledge_completion() {
    let base = SessionV1::new(config(PolicyV1::Clean)).unwrap();
    let fitted = model(&base, &[], &stochastic_emit());
    // Negative zero is zero numerically; the frozen target retains its bits.
    let frozen = target(/*terminal_value*/ Some(-0.0));
    assert_eq!(
        frozen.continuation_value(&terminal()).unwrap().to_bits(),
        (-0.0_f64).to_bits()
    );
    let adapter = valuator(fitted, frozen);
    let mut owner = base.clone();
    let record = adapter
        .choose_joint_emit(&mut owner, context(&base), &control(/*units*/ 6))
        .unwrap();
    assert_eq!(record.table.estimates().len(), 1);
    assert!((record.selected.value + 1.0_f64.cosh().ln()).abs() < 1e-14);
    assert_eq!(record.selected.action, ActionV1::Emit);
    assert_eq!(record.selected.cost_macs, 330_240);
    assert_eq!(owner.snapshot().remaining_macs, 17_408);
    assert_eq!(owner.snapshot().phase, PhaseV1::AwaitOutputs);
    assert_eq!(owner.output_digests(), None);
    let pending = owner.clone();
    let snapshot = owner.snapshot();
    assert_eq!(
        adapter.choose_joint_emit(&mut owner, context(&pending), &control(/*units*/ 6)),
        Err(JointEmissionError::Portfolio(JointPortfolioError::Owner(
            PortfolioError::PendingExecution,
        )))
    );
    assert_eq!(owner, pending);
    let outputs = ["out-text", "out-audio", "out-image", "out-video"].map(digest);
    let mut incomplete = outputs;
    incomplete[2] = Digest32::ZERO;
    assert_eq!(
        owner.confirm_emission(
            snapshot.session_id,
            snapshot.version,
            snapshot.joint_digest(),
            incomplete
        ),
        Err(PortfolioError::InvalidOutputs)
    );
    assert_eq!(owner, pending);
    assert_eq!(
        owner.confirm_emission(
            snapshot.session_id,
            snapshot.version,
            digest("wrong-latents"),
            outputs
        ),
        Err(PortfolioError::SnapshotMismatch)
    );
    assert_eq!(owner, pending);
    owner
        .confirm_emission(
            snapshot.session_id,
            snapshot.version,
            snapshot.joint_digest(),
            outputs,
        )
        .unwrap();
    assert_eq!(owner.snapshot().phase, PhaseV1::Sealed);
    assert_eq!(owner.output_digests(), Some(outputs));
}

#[test]
fn committed_refinement_does_not_require_currently_ineligible_emit_support() {
    let base = SessionV1::new(config(PolicyV1::Committed(vec![ModalityV1::Audio]))).unwrap();
    let adapter = valuator(
        model(&base, &[ModalityV1::Audio], &[]),
        target(/*terminal_value*/ None),
    );
    let mut owner = base.clone();
    let record = adapter
        .choose_joint_emit(&mut owner, context(&base), &control(/*units*/ 3))
        .unwrap();
    assert_eq!(record.table.estimates().len(), 1);
    assert_eq!(
        record.table.estimates()[0].source.action_id,
        joint_portfolio_refine_id_v1(ModalityV1::Audio).unwrap()
    );
    assert_eq!(record.selected.action, ActionV1::Refine(ModalityV1::Audio));
    assert_eq!(
        record.after.phase,
        PhaseV1::AwaitRefinement(ModalityV1::Audio)
    );
    assert!(record.after.remaining_macs >= 330_240);
}

#[test]
fn refinement_cannot_skip_decoder_execution_by_reaching_the_emit_terminal() {
    let base = SessionV1::new(config(PolicyV1::Committed(vec![ModalityV1::Audio]))).unwrap();
    let action_id = joint_portfolio_refine_id_v1(ModalityV1::Audio).unwrap();
    let fitted = fit_joint_transition_model(
        id("wrong-refinement-model"),
        digest("wrong-refinement-dataset"),
        vec![WorldModelSampleV1 {
            sample_id: id("wrong-refinement-sample"),
            state_id: joint_portfolio_state_id_v1(&base, context(&base).generation_context)
                .unwrap(),
            action_id: action_id.clone(),
            next_state_id: terminal(),
            outcome: FixedQ32::ZERO,
            evidence_digest: digest("wrong-refinement-evidence"),
        }],
    )
    .unwrap();
    let adapter = valuator(fitted, target(/*terminal_value*/ Some(0.0)));
    let mut owner = base.clone();
    assert_eq!(
        adapter.choose_joint_emit(&mut owner, context(&base), &control(/*units*/ 3)),
        Err(JointEmissionError::RefinementReachedTerminal { action_id })
    );
    assert_eq!(owner, base);
}

#[test]
fn stale_snapshot_and_changed_generation_context_cannot_reuse_the_same_table() {
    let base = SessionV1::new(config(PolicyV1::Adaptive)).unwrap();
    let adapter = valuator(
        model(&base, &MODALITIES, &stochastic_emit()),
        target(/*terminal_value*/ Some(0.0)),
    );
    let original = context(&base);
    let mut stale = original;
    stale.snapshot.version += 1;
    let zero_context = PortfolioJointContextV1 {
        generation_context: Digest32::ZERO,
        ..original
    };
    let changed_context = PortfolioJointContextV1 {
        generation_context: digest("different-decoder-law"),
        ..original
    };
    for (input, error) in [
        (stale, JointPortfolioError::SnapshotMismatch),
        (
            zero_context,
            JointPortfolioError::Owner(PortfolioError::InvalidConfiguration),
        ),
        (
            changed_context,
            JointPortfolioError::Estimation(JointActionTableError::WorldModel(
                WorldModelError::UnsupportedStateAction,
            )),
        ),
    ] {
        let mut owner = base.clone();
        assert_eq!(
            adapter.choose_joint_emit(&mut owner, input, &control(/*units*/ 18)),
            Err(JointEmissionError::Portfolio(error))
        );
        assert_eq!(owner, base);
    }
}
