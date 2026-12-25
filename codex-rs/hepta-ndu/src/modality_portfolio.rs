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

/// Complete canonical action order for the fixed MP1 research profile.
pub const ACTIONS: [ActionV1; 5] = [
    ActionV1::Emit,
    ActionV1::Refine(ModalityV1::Text),
    ActionV1::Refine(ModalityV1::Audio),
    ActionV1::Refine(ModalityV1::Image),
    ActionV1::Refine(ModalityV1::Video),
];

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

    /// Exact decision identity, including policy, goal, costs, budget, and phase.
    /// The latent-only joint digest remains the acknowledgment wire identity.
    pub fn decision_context_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.modality-portfolio.decision-context.v1\0".to_vec();
        for value in [
            self.config.session_id,
            self.config.budget_macs,
            self.config.init_macs,
            self.state.session_id,
            self.state.version,
            self.state.remaining_macs,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes.extend_from_slice(&self.config.q_index.to_be_bytes());
        bytes.extend_from_slice(self.config.q_digest.as_array());
        bytes.extend_from_slice(&self.config.max_refinements.to_be_bytes());
        for value in self
            .config
            .decoder_macs
            .into_iter()
            .chain(self.config.refine_macs)
        {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for hash in self
            .config
            .latent_digests
            .into_iter()
            .chain(self.state.latent_digests)
        {
            bytes.extend_from_slice(hash.as_array());
        }
        for count in self.state.counts {
            bytes.extend_from_slice(&count.to_be_bytes());
        }
        match &self.config.policy {
            PolicyV1::Adaptive => bytes.push(0),
            PolicyV1::Clean => bytes.push(1),
            PolicyV1::Committed(plan) => {
                bytes.extend_from_slice(&[2, plan.len() as u8]);
                bytes.extend(plan.iter().map(|modality| *modality as u8));
            }
        }
        match self.state.phase {
            PhaseV1::Ready => bytes.push(0),
            PhaseV1::AwaitRefinement(modality) => bytes.extend_from_slice(&[1, modality as u8]),
            PhaseV1::AwaitOutputs => bytes.push(2),
            PhaseV1::Sealed => bytes.push(3),
        }
        match self.output_digests {
            None => bytes.push(0),
            Some(hashes) => {
                bytes.push(1);
                for hash in hashes {
                    bytes.extend_from_slice(hash.as_array());
                }
            }
        }
        Digest32::of_bytes(&bytes)
    }

    /// Candidate support under the registered MP1 profile and current policy.
    pub fn eligible_actions(&self) -> Result<Vec<ActionV1>, PortfolioError> {
        self.check_version(self.state.session_id, self.state.version)?;
        if self.state.phase != PhaseV1::Ready {
            return Err(PortfolioError::PendingExecution);
        }
        Ok(ACTIONS
            .into_iter()
            .filter(|action| self.action_is_eligible(*action))
            .collect())
    }

    /// Registered physical cost, separate from any soft utility fee.
    pub fn action_cost_macs(&self, action: ActionV1) -> u64 {
        match action {
            ActionV1::Emit => self.config.decoder_macs.into_iter().sum(),
            ActionV1::Refine(modality) => self.config.refine_macs[modality as usize],
        }
    }

    fn action_is_eligible(&self, action: ActionV1) -> bool {
        let depth = self.state.total_refinements();
        let emit_cost = self.action_cost_macs(ActionV1::Emit);
        let physically_feasible = match action {
            ActionV1::Emit => self.state.remaining_macs >= emit_cost,
            ActionV1::Refine(_) => {
                depth < self.config.max_refinements
                    && self
                        .action_cost_macs(action)
                        .checked_add(emit_cost)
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

    fn check_version(&self, session_id: u64, version: u64) -> Result<(), PortfolioError> {
        if self.state.phase == PhaseV1::Sealed {
            return Err(PortfolioError::Sealed);
        }
        if (session_id, version) != (self.state.session_id, self.state.version) {
            return Err(PortfolioError::SnapshotMismatch);
        }
        Ok(())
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
            if candidate.cost_macs != self.action_cost_macs(candidate.action) {
                return Err(PortfolioError::CostMismatch);
            }
            if ordered[index].replace(*candidate).is_some() {
                return Err(PortfolioError::InvalidTable);
            }
        }
        let mut selected: Option<ActionValueV1> = None;
        for candidate in ordered.into_iter().flatten() {
            if !self.action_is_eligible(candidate.action) {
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
