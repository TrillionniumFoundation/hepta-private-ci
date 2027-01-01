//! MP1 research owner: compare supplied utilities, charge registered costs,
//! and require actual-neural acknowledgments. This does not solve Bellman
//! equations, execute kernels, authenticate hashes, or grant dispatch authority.

use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ModalityV1 {
    Text,
    Audio,
    Image,
    Video,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ActionV1 {
    Emit,
    Refine(ModalityV1),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum PolicyV1 {
    Adaptive,
    Committed(Vec<ModalityV1>),
    Clean,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ConfigV1 {
    pub session_id: u64,
    pub q_index: u32,
    pub q_digest: Digest32,
    pub budget_macs: u64,
    pub init_macs: u64,
    pub max_refinements: u16,
    pub decoder_macs: [u64; 4],
    pub refine_macs: [u64; 4],
    pub latent_digests: [Digest32; 4],
    pub policy: PolicyV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PhaseV1 {
    Ready,
    AwaitRefinement(ModalityV1),
    AwaitOutputs,
    Sealed,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SnapshotV1 {
    pub session_id: u64,
    pub version: u64,
    pub remaining_macs: u64,
    pub counts: [u16; 4],
    pub latent_digests: [Digest32; 4],
    pub phase: PhaseV1,
}

impl SnapshotV1 {
    pub fn joint_digest(self) -> Digest32 {
        bundle_digest(
            b"hepta.modality-portfolio.latents.v1\0",
            &self.latent_digests,
        )
    }

    pub fn total_refinements(self) -> u16 {
        self.counts.into_iter().sum()
    }
}

pub(crate) fn bundle_digest(domain: &[u8], hashes: &[Digest32; 4]) -> Digest32 {
    Digest32::of_parts(&[
        domain,
        hashes[0].as_array(),
        hashes[1].as_array(),
        hashes[2].as_array(),
        hashes[3].as_array(),
    ])
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ActionValueV1 {
    pub action: ActionV1,
    pub value: f64,
    pub cost_macs: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct OwnerMenuEntryV1 {
    pub action: ActionV1,
    pub cost_macs: u64,
    pub eligible: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PortfolioError {
    InvalidConfiguration,
    InvalidProfile,
    InvalidTable,
    NonFiniteValue,
    CostMismatch,
    NonZeroIneligible,
    SnapshotMismatch,
    PendingExecution,
    Sealed,
    ActionMismatch,
    UnrelatedLatentChanged,
    InvalidOutputs,
    InvalidProtocol,
    SessionSequence,
}

impl fmt::Display for PortfolioError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl Error for PortfolioError {}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SessionV1 {
    config: ConfigV1,
    state: SnapshotV1,
    output_digests: Option<[Digest32; 4]>,
}

impl SessionV1 {
    pub fn new(config: ConfigV1) -> Result<Self, PortfolioError> {
        if config.session_id == 0
            || config.q_index >= 8
            || config.q_digest.is_zero()
            || config.latent_digests.into_iter().any(Digest32::is_zero)
            || matches!(&config.policy, PolicyV1::Committed(plan) if plan.len() > 2)
        {
            return Err(PortfolioError::InvalidConfiguration);
        }
        if config.budget_macs != 351_232
            || config.init_macs != 3_584
            || config.max_refinements != 2
            || config.decoder_macs != [6_656, 69_632, 53_248, 200_704]
            || config.refine_macs != [8_704; 4]
        {
            return Err(PortfolioError::InvalidProfile);
        }
        Ok(Self {
            state: SnapshotV1 {
                session_id: config.session_id,
                version: 0,
                remaining_macs: config.budget_macs - config.init_macs,
                counts: [0; 4],
                latent_digests: config.latent_digests,
                phase: PhaseV1::Ready,
            },
            config,
            output_digests: None,
        })
    }

    pub fn snapshot(&self) -> SnapshotV1 {
        self.state
    }

    pub fn output_digests(&self) -> Option<[Digest32; 4]> {
        self.output_digests
    }

    /// Registered physical cost, including for an ineligible zero placeholder.
    pub fn action_cost(&self, action: ActionV1) -> u64 {
        match action {
            ActionV1::Emit => self.config.decoder_macs.into_iter().sum(),
            ActionV1::Refine(modality) => self.config.refine_macs[modality as usize],
        }
    }

    /// Immutable MP1 profile and policy identity, separate from live state.
    /// This does not authenticate the caller's declared Q-profile digest.
    pub fn profile_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.modality-portfolio.profile.v1\0".to_vec();
        bytes.extend_from_slice(&self.config.q_index.to_be_bytes());
        bytes.extend_from_slice(self.config.q_digest.as_array());
        for cost in [self.config.budget_macs, self.config.init_macs]
            .into_iter()
            .chain(self.config.decoder_macs)
            .chain(self.config.refine_macs)
        {
            bytes.extend_from_slice(&cost.to_be_bytes());
        }
        bytes.extend_from_slice(&self.config.max_refinements.to_be_bytes());
        match &self.config.policy {
            PolicyV1::Adaptive => bytes.push(0),
            PolicyV1::Clean => bytes.push(1),
            PolicyV1::Committed(plan) => {
                bytes.push(2);
                bytes.push(plan.len() as u8);
                bytes.extend(plan.iter().map(|modality| *modality as u8));
            }
        }
        Digest32::of_bytes(&bytes)
    }

    /// Read owner feasibility without charging or executing.
    /// Costs are MP1 dense MAC units, not latency or Bellman structural work.
    pub fn eligible_actions(&self) -> Result<Vec<(ActionV1, u64)>, PortfolioError> {
        Ok(self
            .ready_menu_v1()?
            .into_iter()
            .filter_map(|entry| entry.eligible.then_some((entry.action, entry.cost_macs)))
            .collect())
    }

    /// Complete read-only menu using the same public cost and eligibility APIs as choose.
    pub(crate) fn ready_menu_v1(&self) -> Result<[OwnerMenuEntryV1; 5], PortfolioError> {
        let eligible = self.eligible_actions()?;
        Ok([
            ActionV1::Emit,
            ActionV1::Refine(ModalityV1::Text),
            ActionV1::Refine(ModalityV1::Audio),
            ActionV1::Refine(ModalityV1::Image),
            ActionV1::Refine(ModalityV1::Video),
        ]
        .map(|action| {
            let cost_macs = self.action_cost(action);
            OwnerMenuEntryV1 {
                action,
                cost_macs,
                eligible: eligible.contains(&(action, cost_macs)),
            }
        }))
    }

    fn check_version(&self, session_id: u64, version: u64) -> Result<(), PortfolioError> {
        if self.state.phase == PhaseV1::Sealed {
            return Err(PortfolioError::Sealed);
        }
        if (session_id, version) != (self.state.session_id, self.state.version) {
            return Err(PortfolioError::SnapshotMismatch);
        }
        Ok(())
    }

    fn eligible_action_v1(&self, action: ActionV1, cost_macs: u64, depth: u16) -> bool {
        let physically_feasible = match action {
            ActionV1::Emit => self.state.remaining_macs >= self.action_cost(ActionV1::Emit),
            ActionV1::Refine(_) => {
                depth < self.config.max_refinements
                    && cost_macs
                        .checked_add(self.action_cost(ActionV1::Emit))
                        .is_some_and(|cost| cost <= self.state.remaining_macs)
            }
        };
        let policy_feasible = match &self.config.policy {
            PolicyV1::Adaptive => true,
            PolicyV1::Clean => action == ActionV1::Emit,
            PolicyV1::Committed(plan) => {
                action
                    == plan
                        .get(usize::from(depth))
                        .copied()
                        .map_or(ActionV1::Emit, ActionV1::Refine)
            }
        };
        physically_feasible && policy_feasible
    }

    /// Read-only menu from the same registered costs and eligibility as choose.
    pub(crate) fn ready_menu_v1(&self) -> Result<[OwnerMenuEntryV1; 5], PortfolioError> {
        match self.state.phase {
            PhaseV1::Ready => {}
            PhaseV1::Sealed => return Err(PortfolioError::Sealed),
            PhaseV1::AwaitRefinement(_) | PhaseV1::AwaitOutputs => {
                return Err(PortfolioError::PendingExecution);
            }
        }
        let depth = self.state.total_refinements();
        Ok([
            ActionV1::Emit,
            ActionV1::Refine(ModalityV1::Text),
            ActionV1::Refine(ModalityV1::Audio),
            ActionV1::Refine(ModalityV1::Image),
            ActionV1::Refine(ModalityV1::Video),
        ]
        .map(|action| {
            let cost_macs = self.action_cost(action);
            OwnerMenuEntryV1 {
                action,
                cost_macs,
                eligible: self.eligible_action_v1(action, cost_macs, depth),
            }
        }))
    }

    pub fn choose(
        &mut self,
        session_id: u64,
        version: u64,
        joint_digest: Digest32,
        actions: &[ActionValueV1],
    ) -> Result<ActionValueV1, PortfolioError> {
        self.check_version(session_id, version)?;
        if self.state.phase != PhaseV1::Ready {
            return Err(PortfolioError::PendingExecution);
        }
        if joint_digest != self.state.joint_digest() {
            return Err(PortfolioError::SnapshotMismatch);
        }
        if actions.len() != 5 {
            return Err(PortfolioError::InvalidTable);
        }
        let mut ordered = [None; 5];
        for candidate in actions {
            if !candidate.value.is_finite() {
                return Err(PortfolioError::NonFiniteValue);
            }
            let index = match candidate.action {
                ActionV1::Emit => 0,
                ActionV1::Refine(m) => 1 + m as usize,
            };
            if candidate.cost_macs != self.action_cost(candidate.action) {
                return Err(PortfolioError::CostMismatch);
            }
            if ordered[index].replace(*candidate).is_some() {
                return Err(PortfolioError::InvalidTable);
            }
        }
        let depth = self.state.total_refinements();
        let mut selected: Option<ActionValueV1> = None;
        for candidate in ordered.into_iter().flatten() {
            if !self.eligible_action_v1(candidate.action, candidate.cost_macs, depth) {
                if candidate.value != 0.0 {
                    return Err(PortfolioError::NonZeroIneligible);
                }
            } else if selected.is_none_or(|best| candidate.value > best.value + 1e-12) {
                selected = Some(candidate);
            }
        }
        let selected = selected.ok_or(PortfolioError::InvalidTable)?;
        self.state.remaining_macs -= selected.cost_macs;
        self.state.version += 1;
        self.state.phase = match selected.action {
            ActionV1::Emit => PhaseV1::AwaitOutputs,
            ActionV1::Refine(m) => {
                self.state.counts[m as usize] += 1;
                PhaseV1::AwaitRefinement(m)
            }
        };
        Ok(selected)
    }

    /// Build a complete value table before the original owner commits one choice.
    ///
    /// The evaluator must not dispatch external work or manufacture confirmation.
    /// This method returns the original owner's pending snapshot after selection.
    pub(crate) fn choose_joint_v1<F, E>(
        &mut self,
        expected: SnapshotV1,
        evaluate: F,
    ) -> Result<(ActionValueV1, SnapshotV1), E>
    where
        F: FnOnce(&ConfigV1, SnapshotV1, &[OwnerMenuEntryV1; 5]) -> Result<[ActionValueV1; 5], E>,
        E: From<PortfolioError>,
    {
        self.check_version(expected.session_id, expected.version)?;
        if self.snapshot() != expected {
            return Err(PortfolioError::SnapshotMismatch.into());
        }
        let menu = self.ready_menu_v1()?;
        let actions = evaluate(&self.config, expected, &menu)?;
        let selected = self.choose(
            expected.session_id,
            expected.version,
            expected.joint_digest(),
            &actions,
        )?;
        Ok((selected, self.snapshot()))
    }

    pub fn confirm_refinement(
        &mut self,
        session_id: u64,
        version: u64,
        modality: ModalityV1,
        hashes: [Digest32; 4],
    ) -> Result<(), PortfolioError> {
        self.check_version(session_id, version)?;
        let PhaseV1::AwaitRefinement(expected) = self.state.phase else {
            return Err(PortfolioError::PendingExecution);
        };
        if modality != expected {
            return Err(PortfolioError::ActionMismatch);
        }
        if hashes.into_iter().any(Digest32::is_zero) {
            return Err(PortfolioError::SnapshotMismatch);
        }
        if hashes
            .iter()
            .zip(self.state.latent_digests)
            .enumerate()
            .any(|(i, (next, old))| i != modality as usize && *next != old)
        {
            return Err(PortfolioError::UnrelatedLatentChanged);
        }
        self.state.latent_digests = hashes;
        self.state.phase = PhaseV1::Ready;
        Ok(())
    }

    pub fn confirm_emission(
        &mut self,
        session_id: u64,
        version: u64,
        joint_digest: Digest32,
        outputs: [Digest32; 4],
    ) -> Result<(), PortfolioError> {
        self.check_version(session_id, version)?;
        if self.state.phase != PhaseV1::AwaitOutputs {
            return Err(PortfolioError::PendingExecution);
        }
        if joint_digest != self.state.joint_digest() {
            return Err(PortfolioError::SnapshotMismatch);
        }
        if outputs.into_iter().any(Digest32::is_zero) {
            return Err(PortfolioError::InvalidOutputs);
        }
        self.output_digests = Some(outputs);
        self.state.phase = PhaseV1::Sealed;
        Ok(())
    }
}

#[cfg(test)]
#[path = "modality_portfolio_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "modality_portfolio_joint_adapter_tests.rs"]
mod joint_adapter_tests;
