//! Local composition of the registered MP1 owner and a frozen empirical joint law.
//! This typed host does not authenticate feedback, dispatch a backend, or grant authority.
//! Rewards are declared NET of physical fees. Structural work and wall time are separate.
use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1;
use codex_hepta_bellman_operator::JointActionTableError;
use codex_hepta_bellman_operator::JointEntropicActionTableV1;
use codex_hepta_bellman_operator::JointWorldModelPredictionV1;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::evaluate_joint_action_table_controlled_v1;
use codex_hepta_bellman_operator::predict_joint_transition;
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
use std::collections::BTreeMap;
use std::time::Duration;
use std::time::Instant;

const ACTIONS: [Action; 5] = [
    Action::Emit,
    Action::Refine(Modality::Text),
    Action::Refine(Modality::Audio),
    Action::Refine(Modality::Image),
    Action::Refine(Modality::Video),
];

/// Immutable host declarations, not signatures or execution capabilities.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct JointPortfolioContextV1 {
    pub objective_digest: Digest32,
    pub body_generation_digest: Digest32,
    pub reward_contract_digest: Digest32,
}

/// Versioned model keys; Emit is the paid terminal output operation.
pub fn joint_portfolio_action_id_v1(action: Action) -> Result<StableId, JointPortfolioErrorV1> {
    let name = match action {
        Action::Emit => "mp1.emit",
        Action::Refine(Modality::Text) => "mp1.refine-text",
        Action::Refine(Modality::Audio) => "mp1.refine-audio",
        Action::Refine(Modality::Image) => "mp1.refine-image",
        Action::Refine(Modality::Video) => "mp1.refine-video",
    };
    StableId::new(name).map_err(|_| JointPortfolioErrorV1::Contract("invalid action ID"))
}

/// Bind the complete represented state, configuration, and declared model context.
/// Sufficiency is limited to MP1; unrepresented history requires a different profile.
pub fn joint_portfolio_state_id_v1(
    config: &Config,
    state: Snapshot,
    context: JointPortfolioContextV1,
) -> Result<StableId, JointPortfolioErrorV1> {
    let mut bytes = b"hepta.agentd.joint-portfolio.state.v1".to_vec();
    for digest in [
        config.q_digest,
        context.objective_digest,
        context.body_generation_digest,
        context.reward_contract_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [
        config.session_id,
        u64::from(config.q_index),
        config.budget_macs,
        config.init_macs,
        u64::from(config.max_refinements),
        state.session_id,
        state.version,
        state.remaining_macs,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    for value in config.decoder_macs.into_iter().chain(config.refine_macs) {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    for digest in config
        .latent_digests
        .into_iter()
        .chain(state.latent_digests)
    {
        bytes.extend_from_slice(digest.as_array());
    }
    for count in state.counts {
        bytes.extend_from_slice(&count.to_be_bytes());
    }
    match &config.policy {
        Policy::Adaptive => bytes.push(0),
        Policy::Clean => bytes.push(1),
        Policy::Committed(plan) => {
            bytes.extend_from_slice(&[2, plan.len() as u8]);
            bytes.extend(plan.iter().map(|modality| *modality as u8));
        }
    }
    bytes.push(match state.phase {
        Phase::Ready => 0,
        Phase::AwaitOutputs => 1,
        Phase::Sealed => 2,
        Phase::AwaitRefinement(modality) => 3 + modality as u8,
    });
    StableId::new(format!("mp1.{}", Digest32::of_bytes(&bytes)))
        .map_err(|_| JointPortfolioErrorV1::Contract("invalid state ID"))
}

fn terminal_id() -> Result<StableId, JointPortfolioErrorV1> {
    StableId::new("mp1.terminal")
        .map_err(|_| JointPortfolioErrorV1::Contract("invalid terminal ID"))
}

#[derive(Clone, Debug, Eq, PartialEq, thiserror::Error)]
pub enum JointPortfolioErrorV1 {
    #[error("registered owner: {0}")]
    Owner(#[from] OwnerError),
    #[error("joint action table: {0}")]
    Table(#[from] JointActionTableError),
    #[error("host work control: {0}")]
    Control(#[from] WorkControlError),
    #[error("invalid joint portfolio contract: {0}")]
    Contract(&'static str),
}

/// Full computed table, original/charged owner snapshots, and separate host costs.
#[derive(Clone, Debug, PartialEq)]
pub struct JointPortfolioDecisionV1 {
    pub before: Snapshot,
    pub after: Snapshot,
    pub selected: ActionValue,
    pub table: JointEntropicActionTableV1,
    pub cumulative_reserved_work: u64,
    pub cumulative_evaluation_wall: Duration,
    pub authority: AuthorityPosture,
}

/// A local observer supplies the actual outcome; this API does not authenticate it.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum JointPortfolioFeedbackV1 {
    Refined {
        version: u64,
        modality: Modality,
        latents: [Digest32; 4],
        net_reward: FixedQ32,
    },
    Emitted {
        version: u64,
        outputs: [Digest32; 4],
        net_reward: FixedQ32,
    },
}

/// Single local session; frozen model/target and original host deadline cannot be reset.
pub struct JointPortfolioHostV1 {
    config: Config,
    context: JointPortfolioContextV1,
    owner: Session,
    model: JointWorldModelV1,
    target: FrozenJointEntropicTargetV1,
    states: BTreeMap<StableId, Snapshot>,
    control: WorkControlV1,
    pending: Option<JointWorldModelPredictionV1>,
    reserved_work: u64,
    evaluation_wall: Duration,
    failed: bool,
}

impl JointPortfolioHostV1 {
    pub fn new(
        config: Config,
        context: JointPortfolioContextV1,
        model: JointWorldModelV1,
        target: FrozenJointEntropicTargetV1,
        states: Vec<Snapshot>,
        control: WorkControlV1,
    ) -> Result<Self, JointPortfolioErrorV1> {
        control.checkpoint(0)?;
        if [
            context.objective_digest,
            context.body_generation_digest,
            context.reward_contract_digest,
        ]
        .into_iter()
        .any(Digest32::is_zero)
            || states.len() > 16_384
        {
            return Err(JointPortfolioErrorV1::Contract("context or state limit"));
        }
        let terminal = terminal_id()?;
        if target.continuation_value(&terminal) != Some(0.0) {
            return Err(JointPortfolioErrorV1::Contract(
                "terminal continuation must be zero",
            ));
        }
        let owner = Session::new(config.clone())?;
        let mut indexed = BTreeMap::new();
        for state in states {
            if state.phase != Phase::Ready
                || indexed
                    .insert(joint_portfolio_state_id_v1(&config, state, context)?, state)
                    .is_some()
            {
                return Err(JointPortfolioErrorV1::Contract(
                    "duplicate or non-ready successor",
                ));
            }
        }
        control.checkpoint(0)?;
        Ok(Self {
            config,
            context,
            owner,
            model,
            target,
            states: indexed,
            control,
            pending: None,
            reserved_work: 0,
            evaluation_wall: Duration::ZERO,
            failed: false,
        })
    }

    #[must_use]
    pub fn snapshot(&self) -> Snapshot {
        self.owner.snapshot()
    }

    #[must_use]
    pub fn outputs(&self) -> Option<[Digest32; 4]> {
        self.owner.output_digests()
    }

    /// Admitted 3N entropic reservations survive failure; they are not MAC counts.
    /// Clone, physical preflight, and provenance costs are recorded only in host wall time.
    #[must_use]
    pub fn evaluation_cost(&self) -> (u64, Duration) {
        (self.reserved_work, self.evaluation_wall)
    }

    /// Evaluate every owner-legal action, then charge exactly one action after the final check.
    /// Unsupported laws fail closed; a failed evaluation cannot be retried on this host.
    pub fn decide(&mut self) -> Result<JointPortfolioDecisionV1, JointPortfolioErrorV1> {
        let legal = self.owner.eligible_actions()?;
        if self.failed {
            return Err(JointPortfolioErrorV1::Contract("failed evaluation"));
        }
        let started = Instant::now();
        let result: Result<_, JointPortfolioErrorV1> = (|| {
            self.control.checkpoint(self.reserved_work)?;
            let before = self.owner.snapshot();
            let state_id = joint_portfolio_state_id_v1(&self.config, before, self.context)?;
            let ids: Vec<_> = legal
                .iter()
                .copied()
                .map(joint_portfolio_action_id_v1)
                .collect::<Result<_, _>>()?;
            let terminal = terminal_id()?;
            for (action, id) in legal.iter().zip(&ids) {
                self.control.checkpoint(self.reserved_work)?;
                let prediction = predict_joint_transition(&self.model, &state_id, id);
                self.control.checkpoint(self.reserved_work)?;
                let prediction = prediction.map_err(JointActionTableError::WorldModel)?;
                let action_work = u64::try_from(prediction.atoms.len())
                    .ok()
                    .and_then(|count| count.checked_mul(3))
                    .ok_or(JointPortfolioErrorV1::Contract("work overflow"))?;
                let total = self
                    .reserved_work
                    .checked_add(action_work)
                    .ok_or(JointPortfolioErrorV1::Contract("work overflow"))?;
                self.control.checkpoint(total)?;
                self.reserved_work = total;
                let mut simulated = self.owner.clone();
                let probe = ACTIONS.map(|item| ActionValue {
                    action: item,
                    value: if item == *action { 1.0 } else { 0.0 },
                    cost_macs: match item {
                        Action::Emit => 330_240,
                        Action::Refine(modality) => self.config.refine_macs[modality as usize],
                    },
                });
                simulated.choose(
                    before.session_id,
                    before.version,
                    before.joint_digest(),
                    &probe,
                )?;
                for atom in &prediction.atoms {
                    self.control.checkpoint(self.reserved_work)?;
                    match action {
                        Action::Emit => {
                            if atom.next_state_id != terminal
                                || self.target.continuation_value(&terminal) != Some(0.0)
                            {
                                return Err(JointPortfolioErrorV1::Contract("nonterminal Emit"));
                            }
                        }
                        Action::Refine(modality) => {
                            let next = self
                                .states
                                .get(&atom.next_state_id)
                                .ok_or(JointPortfolioErrorV1::Contract("unbound successor"))?;
                            let mut branch = simulated.clone();
                            branch.confirm_refinement(
                                before.session_id,
                                before.version + 1,
                                *modality,
                                next.latent_digests,
                            )?;
                            if branch.snapshot() != *next {
                                return Err(JointPortfolioErrorV1::Contract(
                                    "impossible successor",
                                ));
                            }
                        }
                    }
                }
            }
            let total = self.reserved_work;
            self.control.checkpoint(total)?;
            let table = evaluate_joint_action_table_controlled_v1(
                &self.model,
                &state_id,
                &ids,
                &self.target,
                &self.control,
            )?;
            let mut actions = ACTIONS.map(|action| ActionValue {
                action,
                value: 0.0,
                cost_macs: match action {
                    Action::Emit => 330_240,
                    Action::Refine(modality) => self.config.refine_macs[modality as usize],
                },
            });
            for (action, estimate) in legal.iter().zip(table.estimates()) {
                if estimate.contract_digest != self.context.reward_contract_digest {
                    return Err(JointPortfolioErrorV1::Contract("reward contract mismatch"));
                }
                let index = match action {
                    Action::Emit => 0,
                    Action::Refine(m) => 1 + *m as usize,
                };
                actions[index].value = estimate.value_f64;
            }
            let mut next = self.owner.clone();
            let selected = next.choose(
                before.session_id,
                before.version,
                before.joint_digest(),
                &actions,
            )?;
            let selected_id = joint_portfolio_action_id_v1(selected.action)?;
            let pending = table
                .estimates()
                .iter()
                .find(|estimate| estimate.source.action_id == selected_id)
                .ok_or(JointPortfolioErrorV1::Contract("incomplete legal table"))?
                .source
                .clone();
            let decision = JointPortfolioDecisionV1 {
                before,
                after: next.snapshot(),
                selected,
                table,
                cumulative_reserved_work: total,
                cumulative_evaluation_wall: self.evaluation_wall + started.elapsed(),
                authority: AuthorityPosture::DENY_ALL,
            };
            self.control.checkpoint(total)?;
            Ok((next, pending, decision))
        })();
        self.evaluation_wall += started.elapsed();
        let (next, pending, mut decision) = match result {
            Ok(prepared) => prepared,
            Err(error) => {
                self.failed = true;
                return Err(error);
            }
        };
        decision.cumulative_evaluation_wall = self.evaluation_wall;
        if let Err(error) = self.control.checkpoint(self.reserved_work) {
            self.failed = true;
            return Err(error.into());
        }
        self.owner = next;
        self.pending = Some(pending);
        Ok(decision)
    }

    /// Confirm an observed JOINT (successor, net reward) atom, never a pair of marginals.
    /// A late actual acknowledgement may settle an already charged action; it does not renew control.
    pub fn confirm(
        &mut self,
        feedback: JointPortfolioFeedbackV1,
    ) -> Result<Snapshot, JointPortfolioErrorV1> {
        let prediction = self
            .pending
            .as_ref()
            .ok_or(JointPortfolioErrorV1::Contract("no pending action"))?;
        let before = self.owner.snapshot();
        let mut next = self.owner.clone();
        let (state_id, net_reward) = match feedback {
            JointPortfolioFeedbackV1::Refined {
                version,
                modality,
                latents,
                net_reward,
            } => {
                next.confirm_refinement(before.session_id, version, modality, latents)?;
                (
                    joint_portfolio_state_id_v1(&self.config, next.snapshot(), self.context)?,
                    net_reward,
                )
            }
            JointPortfolioFeedbackV1::Emitted {
                version,
                outputs,
                net_reward,
            } => {
                next.confirm_emission(before.session_id, version, before.joint_digest(), outputs)?;
                (terminal_id()?, net_reward)
            }
        };
        if !prediction
            .atoms
            .iter()
            .any(|atom| atom.next_state_id == state_id && atom.outcome == net_reward)
        {
            return Err(JointPortfolioErrorV1::Contract(
                "unsupported joint feedback",
            ));
        }
        self.owner = next;
        self.pending = None;
        Ok(self.owner.snapshot())
    }
}
