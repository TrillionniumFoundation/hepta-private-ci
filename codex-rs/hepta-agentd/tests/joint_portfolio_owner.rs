use codex_hepta_agentd::JointPortfolioContextV1;
use codex_hepta_agentd::JointPortfolioErrorV1;
use codex_hepta_agentd::JointPortfolioFeedbackV1;
use codex_hepta_agentd::JointPortfolioHostV1;
use codex_hepta_agentd::joint_portfolio_action_id_v1;
use codex_hepta_agentd::joint_portfolio_state_id_v1;
use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_ndu::ModalityPortfolioActionV1 as Action;
use codex_hepta_ndu::ModalityPortfolioActionValueV1 as ActionValue;
use codex_hepta_ndu::ModalityPortfolioConfigV1 as Config;
use codex_hepta_ndu::ModalityPortfolioErrorV1 as OwnerError;
use codex_hepta_ndu::ModalityPortfolioPhaseV1 as Phase;
use codex_hepta_ndu::ModalityPortfolioPolicyV1 as Policy;
use codex_hepta_ndu::ModalityPortfolioSessionV1 as Session;
use codex_hepta_ndu::ModalityPortfolioSnapshotV1 as Snapshot;
use codex_hepta_ndu::PortfolioModalityV1 as Modality;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use std::collections::BTreeSet;

type FixtureResult<T> = Result<T, Box<dyn std::error::Error>>;

fn digest(value: usize) -> Digest32 {
    Digest32::of_bytes(&value.to_be_bytes())
}
fn id(value: &str) -> FixtureResult<StableId> {
    Ok(StableId::new(value)?)
}
fn quarter(value: i64) -> FixedQ32 {
    FixedQ32::from_raw(FixedQ32::ONE.raw() / 4 * value)
}
fn context() -> JointPortfolioContextV1 {
    JointPortfolioContextV1 {
        objective_digest: digest(90),
        body_generation_digest: digest(91),
        reward_contract_digest: digest(92),
    }
}
fn config(policy: Policy) -> Config {
    Config {
        session_id: 1,
        q_index: 0,
        q_digest: digest(10),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: [digest(1), digest(2), digest(3), digest(4)],
        policy,
    }
}
fn force(session: &mut Session, action: Action) -> FixtureResult<()> {
    let before = session.snapshot();
    let actions = [
        Action::Emit,
        Action::Refine(Modality::Text),
        Action::Refine(Modality::Audio),
        Action::Refine(Modality::Image),
        Action::Refine(Modality::Video),
    ]
    .map(|item| ActionValue {
        action: item,
        value: if item == action { 1.0 } else { 0.0 },
        cost_macs: if item == Action::Emit { 330_240 } else { 8_704 },
    });
    assert_eq!(
        session
            .choose(
                before.session_id,
                before.version,
                before.joint_digest(),
                &actions
            )?
            .action,
        action
    );
    Ok(())
}
struct Fixture {
    config: Config,
    states: Vec<Snapshot>,
    samples: Vec<WorldModelSampleV1>,
    values: Vec<(StableId, f64)>,
}
impl Fixture {
    fn new(policy: Policy) -> FixtureResult<Self> {
        let config = config(policy);
        let initial = Session::new(config.clone())?;
        let mut this = Self {
            config,
            states: vec![],
            samples: vec![],
            values: vec![(id("mp1.terminal")?, 0.0)],
        };
        this.expand(initial)?;
        Ok(this)
    }
    fn expand(&mut self, session: Session) -> FixtureResult<()> {
        let state = session.snapshot();
        let state_id = joint_portfolio_state_id_v1(&self.config, state, context())?;
        self.states.push(state);
        for action in session.eligible_actions()? {
            let alternatives = if state.version == 0 && action == Action::Refine(Modality::Text) {
                2
            } else {
                1
            };
            for branch in 0..alternatives {
                let serial = self.samples.len() + 100;
                let mut next = session.clone();
                force(&mut next, action)?;
                let (next_id, outcome) = match action {
                    Action::Emit => (id("mp1.terminal")?, quarter(1)),
                    Action::Refine(modality) => {
                        let mut latents = state.latent_digests;
                        latents[modality as usize] = digest(serial);
                        next.confirm_refinement(
                            state.session_id,
                            state.version + 1,
                            modality,
                            latents,
                        )?;
                        let key =
                            joint_portfolio_state_id_v1(&self.config, next.snapshot(), context())?;
                        let (value, reward) = if alternatives == 2 {
                            if branch == 0 {
                                (1.25, quarter(-2))
                            } else {
                                (0.25, quarter(2))
                            }
                        } else {
                            (0.5, quarter(0))
                        };
                        self.values.push((key.clone(), value));
                        (key, reward)
                    }
                };
                self.samples.push(WorldModelSampleV1 {
                    sample_id: id(&format!("sample-{serial}"))?,
                    state_id: state_id.clone(),
                    action_id: joint_portfolio_action_id_v1(action)?,
                    next_state_id: next_id,
                    outcome,
                    evidence_digest: digest(serial + 10_000),
                });
                if action != Action::Emit {
                    self.expand(next)?;
                }
            }
        }
        Ok(())
    }
    fn host(&self, control: WorkControlV1) -> FixtureResult<JointPortfolioHostV1> {
        let model = fit_joint_transition_model(id("model-v1")?, digest(80), self.samples.clone())?;
        let target = FrozenJointEntropicTargetV1::new(
            id("target-v1")?,
            context().reward_contract_digest,
            /*eta*/ 1.0,
            self.values.clone(),
        )?;
        Ok(JointPortfolioHostV1::new(
            self.config.clone(),
            context(),
            model,
            target,
            self.states.clone(),
            control,
        )?)
    }
}
fn control(units: u64) -> FixtureResult<WorkControlV1> {
    Ok(WorkControlV1::new(/*max_duration_millis*/ 60_000, units)?.0)
}

#[test]
fn complete_joint_law_drives_registered_owner_until_paid_stop() {
    let fixture = Fixture::new(Policy::Adaptive).unwrap();
    let mut host = fixture.host(control(36).unwrap()).unwrap();
    let first = host.decide().unwrap();
    assert_eq!(first.selected.action, Action::Refine(Modality::Text));
    assert_eq!(first.table.estimates().len(), 5);
    assert_eq!(first.table.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(first.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        (
            first.before.remaining_macs,
            first.after.remaining_macs,
            first.cumulative_reserved_work
        ),
        (347_648, 338_944, 18)
    );
    let selected = &first.table.estimates()[1];
    assert_eq!(selected.source.atoms.len(), 2);
    assert!((selected.value_f64 - 0.75).abs() < 1e-12);
    assert_eq!(
        (
            selected.numerical_error_bound,
            selected.population_error_bound
        ),
        (None, None)
    );
    assert!(matches!(
        host.decide(),
        Err(JointPortfolioErrorV1::Owner(OwnerError::PendingExecution))
    ));
    let atom = &selected.source.atoms[0];
    let next = fixture
        .states
        .iter()
        .find(|state| {
            joint_portfolio_state_id_v1(&fixture.config, **state, context()).unwrap()
                == atom.next_state_id
        })
        .unwrap();
    // Both marginals exist, but the crossed pair does not: reject it without changing pending state.
    let pending = host.snapshot();
    assert!(matches!(
        host.confirm(JointPortfolioFeedbackV1::Refined {
            version: 1,
            modality: Modality::Text,
            latents: next.latent_digests,
            net_reward: selected.source.atoms[1].outcome
        }),
        Err(JointPortfolioErrorV1::Contract(
            "unsupported joint feedback"
        ))
    ));
    assert_eq!(host.snapshot(), pending);
    assert_eq!(
        host.confirm(JointPortfolioFeedbackV1::Refined {
            version: 1,
            modality: Modality::Text,
            latents: next.latent_digests,
            net_reward: atom.outcome
        })
        .unwrap(),
        *next
    );
    let second = host.decide().unwrap();
    assert_eq!(second.selected.action, Action::Refine(Modality::Text));
    assert_eq!(second.cumulative_reserved_work, 33);
    let atom = &second.table.estimates()[1].source.atoms[0];
    let next = fixture
        .states
        .iter()
        .find(|state| {
            joint_portfolio_state_id_v1(&fixture.config, **state, context()).unwrap()
                == atom.next_state_id
        })
        .unwrap();
    host.confirm(JointPortfolioFeedbackV1::Refined {
        version: 2,
        modality: Modality::Text,
        latents: next.latent_digests,
        net_reward: atom.outcome,
    })
    .unwrap();
    let stop = host.decide().unwrap();
    assert_eq!(
        (
            stop.selected.action,
            stop.table.estimates().len(),
            stop.after.remaining_macs,
            stop.cumulative_reserved_work
        ),
        (Action::Emit, 1, 0, 36)
    );
    let outputs = [digest(501), digest(502), digest(503), digest(504)];
    assert!(matches!(
        host.confirm(JointPortfolioFeedbackV1::Emitted {
            version: 2,
            outputs,
            net_reward: quarter(1)
        }),
        Err(JointPortfolioErrorV1::Owner(OwnerError::SnapshotMismatch))
    ));
    let final_state = host
        .confirm(JointPortfolioFeedbackV1::Emitted {
            version: 3,
            outputs,
            net_reward: quarter(1),
        })
        .unwrap();
    assert_eq!(final_state.phase, Phase::Sealed);
    assert_eq!(host.outputs(), Some(outputs));
    assert!(matches!(
        host.decide(),
        Err(JointPortfolioErrorV1::Owner(OwnerError::Sealed))
    ));
}

#[test]
fn missing_legal_action_abstains_without_charging_or_pruning_the_menu() {
    let mut fixture = Fixture::new(Policy::Adaptive).unwrap();
    let root = joint_portfolio_state_id_v1(&fixture.config, fixture.states[0], context()).unwrap();
    fixture.samples.retain(|sample| {
        sample.state_id != root
            || sample.action_id
                != joint_portfolio_action_id_v1(Action::Refine(Modality::Video)).unwrap()
    });
    let mut host = fixture.host(control(100).unwrap()).unwrap();
    let before = host.snapshot();
    assert!(host.decide().is_err());
    assert_eq!(host.snapshot(), before);
    // Emit, Text (two atoms), Audio, Image were admitted before the missing Video law.
    assert_eq!(host.evaluation_cost().0, 15);
    assert!(matches!(
        host.decide(),
        Err(JointPortfolioErrorV1::Contract("failed evaluation"))
    ));
}

#[test]
fn cancelled_control_does_not_charge_the_action() {
    let fixture = Fixture::new(Policy::Adaptive).unwrap();
    let (control, cancellation) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 100,
    )
    .unwrap();
    let mut host = fixture.host(control).unwrap();
    let before = host.snapshot();
    cancellation.cancel();
    assert!(matches!(
        host.decide(),
        Err(JointPortfolioErrorV1::Control(WorkControlError::Cancelled))
    ));
    assert_eq!(host.snapshot(), before);
}

#[test]
fn cumulative_work_limit_survives_feedback_without_a_new_deadline() {
    let fixture = Fixture::new(Policy::Committed(vec![Modality::Text])).unwrap();
    let mut host = fixture.host(control(6).unwrap()).unwrap();
    let decision = host.decide().unwrap();
    let atom = &decision.table.estimates()[0].source.atoms[0];
    let next = fixture
        .states
        .iter()
        .find(|state| {
            joint_portfolio_state_id_v1(&fixture.config, **state, context()).unwrap()
                == atom.next_state_id
        })
        .unwrap();
    host.confirm(JointPortfolioFeedbackV1::Refined {
        version: 1,
        modality: Modality::Text,
        latents: next.latent_digests,
        net_reward: atom.outcome,
    })
    .unwrap();
    let before = host.snapshot();
    assert!(matches!(
        host.decide(),
        Err(JointPortfolioErrorV1::Control(
            WorkControlError::OperationBudgetExceeded
        ))
    ));
    assert_eq!(host.snapshot(), before);
    assert_eq!(host.evaluation_cost().0, 6);
}

#[test]
fn physical_successor_and_nonzero_terminal_continuation_are_rejected() {
    let mut fixture = Fixture::new(Policy::Adaptive).unwrap();
    let index = fixture
        .samples
        .iter()
        .position(|sample| {
            sample.action_id
                == joint_portfolio_action_id_v1(Action::Refine(Modality::Text)).unwrap()
        })
        .unwrap();
    let old_id = fixture.samples[index].next_state_id.clone();
    let position = fixture
        .states
        .iter()
        .position(|state| {
            joint_portfolio_state_id_v1(&fixture.config, *state, context()).unwrap() == old_id
        })
        .unwrap();
    let mut impossible = fixture.states[position];
    impossible.remaining_macs += 1;
    let bad_id = joint_portfolio_state_id_v1(&fixture.config, impossible, context()).unwrap();
    fixture.samples[index].next_state_id = bad_id.clone();
    fixture.states.push(impossible);
    fixture.values.push((bad_id, 0.5));
    let mut host = fixture.host(control(100).unwrap()).unwrap();
    let before = host.snapshot();
    assert!(matches!(
        host.decide(),
        Err(JointPortfolioErrorV1::Contract("impossible successor"))
    ));
    assert_eq!(host.snapshot(), before);
    // Emit plus both Text atoms were reserved before the impossible successor failed.
    assert_eq!(host.evaluation_cost().0, 9);

    // The same impossible physical successor must not be inspected before budget admission.
    let mut low_budget = fixture.host(control(3).unwrap()).unwrap();
    let low_before = low_budget.snapshot();
    assert!(matches!(
        low_budget.decide(),
        Err(JointPortfolioErrorV1::Control(
            WorkControlError::OperationBudgetExceeded
        ))
    ));
    assert_eq!(low_budget.snapshot(), low_before);
    assert_eq!(low_budget.evaluation_cost().0, 3);

    fixture.values[0].1 = 1.0;
    let model =
        fit_joint_transition_model(id("model-v1").unwrap(), digest(80), fixture.samples).unwrap();
    let target = FrozenJointEntropicTargetV1::new(
        id("target-v1").unwrap(),
        context().reward_contract_digest,
        /*eta*/ 1.0,
        fixture.values,
    )
    .unwrap();
    assert!(matches!(
        JointPortfolioHostV1::new(
            fixture.config,
            context(),
            model,
            target,
            fixture.states,
            control(100).unwrap()
        ),
        Err(JointPortfolioErrorV1::Contract(
            "terminal continuation must be zero"
        ))
    ));
}

#[test]
fn state_key_keeps_budget_counts_phase_and_model_context() {
    let config = config(Policy::Adaptive);
    let state = Session::new(config.clone()).unwrap().snapshot();
    let mut variants = vec![state];
    let mut next = state;
    next.remaining_macs -= 1;
    variants.push(next);
    let mut next = state;
    next.counts[0] = 1;
    variants.push(next);
    let mut next = state;
    next.phase = Phase::AwaitOutputs;
    variants.push(next);
    let mut keys: BTreeSet<_> = variants
        .into_iter()
        .map(|value| joint_portfolio_state_id_v1(&config, value, context()).unwrap())
        .collect();
    let mut other = context();
    other.body_generation_digest = digest(1_000);
    keys.insert(joint_portfolio_state_id_v1(&config, state, other).unwrap());
    assert_eq!(keys.len(), 5);
}
