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

    /// Fixed task/profile identity, separate from a fitted continuation target.
    pub fn objective_identity(&self) -> (u32, Digest32) {
        (self.config.q_index, self.config.q_digest)
    }

    /// The immutable policy regime also determines future feasible controls.
    pub fn policy(&self) -> &PolicyV1 {
        &self.config.policy
    }

    /// Canonical action order and owner-authoritative eligibility. Reading this
    /// table never charges MACs or advances a session.
    pub fn action_specs(&self) -> Result<[ActionSpecV1; 5], PortfolioError> {
        if self.state.phase == PhaseV1::Sealed {
            return Err(PortfolioError::Sealed);
        }
        if self.state.phase != PhaseV1::Ready {
            return Err(PortfolioError::PendingExecution);
        }
        Ok([
            ActionV1::Emit,
            ActionV1::Refine(ModalityV1::Text),
            ActionV1::Refine(ModalityV1::Audio),
            ActionV1::Refine(ModalityV1::Image),
            ActionV1::Refine(ModalityV1::Video),
        ]
        .map(|action| {
            let cost_macs = match action {
                ActionV1::Emit => 330_240,
                ActionV1::Refine(m) => self.config.refine_macs[m as usize],
            };
            let depth = self.state.total_refinements();
            let physical = match action {
                ActionV1::Emit => self.state.remaining_macs >= cost_macs,
                ActionV1::Refine(_) => {
                    depth < self.config.max_refinements
                        && cost_macs
                            .checked_add(330_240)
                            .is_some_and(|cost| cost <= self.state.remaining_macs)
                }
            };
            let policy = match &self.config.policy {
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
            ActionSpecV1 {
                action,
                cost_macs,
                eligible: physical && policy,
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
            let (index, cost) = match candidate.action {
                ActionV1::Emit => (0, 330_240),
                ActionV1::Refine(m) => (1 + m as usize, self.config.refine_macs[m as usize]),
            };
            if candidate.cost_macs != cost {
                return Err(PortfolioError::CostMismatch);
            }
            if ordered[index].replace(*candidate).is_some() {
                return Err(PortfolioError::InvalidTable);
            }
        }
        let specs = self.action_specs()?;
        let mut selected: Option<ActionValueV1> = None;
        for (candidate, spec) in ordered.into_iter().flatten().zip(specs) {
            if !spec.eligible {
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

/// Eligibility and physical cost supplied by the MP1 owner, without a value.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ActionSpecV1 {
    pub action: ActionV1,
    pub cost_macs: u64,
    pub eligible: bool,
}

#[cfg(test)]
#[path = "modality_portfolio_tests.rs"]
mod tests;
