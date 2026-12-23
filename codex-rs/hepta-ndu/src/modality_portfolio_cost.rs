//! Registered charges only; acknowledgement is not authenticated execution.
use super::ConfigV1;
use super::PhaseV1;
use super::PolicyV1;
use super::PortfolioError;
use super::SessionV1;
use super::SnapshotV1;
use codex_hepta_types::Digest32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct RegisteredCostStateV1 {
    pub initial_macs: u64,
    pub acknowledged_macs: u64,
    pub reserved_macs: u64,
    pub uncertain_macs: u64,
    pub remaining_macs: u64,
}

/// Binding supplied by the host's external recovery store.
/// A pin supplied with an untrusted checkpoint is not authentication.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct RecoveryPinV1 {
    pub session_id: u64,
    pub version: u64,
    pub checkpoint_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct RecoveryCheckpointV1 {
    pub config_digest: Digest32,
    pub state: SnapshotV1,
    pub outputs: Option<[Digest32; 4]>,
    pub pending_uncertain: bool,
}

impl RecoveryCheckpointV1 {
    pub fn pin(&self) -> RecoveryPinV1 {
        let mut bytes = b"hepta.modality-portfolio.checkpoint.v1\0".to_vec();
        bytes.extend_from_slice(self.config_digest.as_array());
        bytes.extend_from_slice(&self.state.session_id.to_be_bytes());
        bytes.extend_from_slice(&self.state.version.to_be_bytes());
        bytes.extend_from_slice(&self.state.remaining_macs.to_be_bytes());
        for count in self.state.counts {
            bytes.extend_from_slice(&count.to_be_bytes());
        }
        for digest in self.state.latent_digests {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.push(match self.state.phase {
            PhaseV1::Ready => 0,
            PhaseV1::AwaitRefinement(modality) => 1 + modality as u8,
            PhaseV1::AwaitOutputs => 5,
            PhaseV1::Sealed => 6,
        });
        match self.outputs {
            None => bytes.push(0),
            Some(outputs) => {
                bytes.push(1);
                for digest in outputs {
                    bytes.extend_from_slice(digest.as_array());
                }
            }
        }
        bytes.push(u8::from(self.pending_uncertain));
        RecoveryPinV1 {
            session_id: self.state.session_id,
            version: self.state.version,
            checkpoint_digest: Digest32::of_bytes(&bytes),
        }
    }
}

fn config_digest(config: &ConfigV1) -> Digest32 {
    let mut bytes = b"hepta.modality-portfolio.recovery-config.v1\0".to_vec();
    bytes.extend_from_slice(&config.session_id.to_be_bytes());
    bytes.extend_from_slice(&config.q_index.to_be_bytes());
    bytes.extend_from_slice(config.q_digest.as_array());
    bytes.extend_from_slice(&config.budget_macs.to_be_bytes());
    bytes.extend_from_slice(&config.init_macs.to_be_bytes());
    bytes.extend_from_slice(&config.max_refinements.to_be_bytes());
    for cost in config.decoder_macs.into_iter().chain(config.refine_macs) {
        bytes.extend_from_slice(&cost.to_be_bytes());
    }
    for digest in config.latent_digests {
        bytes.extend_from_slice(digest.as_array());
    }
    match &config.policy {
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

impl SessionV1 {
    pub fn registered_cost_state(&self) -> RegisteredCostStateV1 {
        let pending = match self.state.phase {
            PhaseV1::Ready | PhaseV1::Sealed => 0,
            PhaseV1::AwaitRefinement(modality) => self.config.refine_macs[modality as usize],
            PhaseV1::AwaitOutputs => self.config.decoder_macs.into_iter().sum(),
        };
        RegisteredCostStateV1 {
            initial_macs: self.config.init_macs,
            acknowledged_macs: self.config.budget_macs
                - self.state.remaining_macs
                - self.config.init_macs
                - pending,
            reserved_macs: if self.pending_uncertain { 0 } else { pending },
            uncertain_macs: if self.pending_uncertain { pending } else { 0 },
            remaining_macs: self.state.remaining_macs,
        }
    }

    /// Unknown never refunds a charge or changes the pending action/phase.
    pub fn mark_execution_uncertain(
        &mut self,
        session_id: u64,
        version: u64,
    ) -> Result<(), PortfolioError> {
        self.check_version(session_id, version)?;
        if !matches!(
            self.state.phase,
            PhaseV1::AwaitRefinement(_) | PhaseV1::AwaitOutputs
        ) {
            return Err(PortfolioError::PendingExecution);
        }
        self.pending_uncertain = true;
        Ok(())
    }

    pub fn recovery_checkpoint(&self) -> RecoveryCheckpointV1 {
        RecoveryCheckpointV1 {
            config_digest: config_digest(&self.config),
            state: self.state,
            outputs: self.output_digests,
            pending_uncertain: self.pending_uncertain,
        }
    }

    /// Restores only into a fresh in-memory owner, without executing an effect.
    /// Persistence, authentic pin selection and rollback protection remain host duties.
    pub fn restore_checkpoint(
        &mut self,
        checkpoint: RecoveryCheckpointV1,
        expected_pin: RecoveryPinV1,
    ) -> Result<(), PortfolioError> {
        if self.state.version != 0 || self.state.phase != PhaseV1::Ready {
            return Err(PortfolioError::RecoveryRequiresFreshSession);
        }
        if checkpoint.pin() != expected_pin {
            return Err(PortfolioError::RecoveryPinMismatch);
        }
        let state = checkpoint.state;
        if checkpoint.config_digest != config_digest(&self.config)
            || state.session_id != self.config.session_id
            || state.latent_digests.into_iter().any(Digest32::is_zero)
        {
            return Err(PortfolioError::InvalidCheckpoint);
        }
        let depth: u32 = state.counts.into_iter().map(u32::from).sum();
        if depth > u32::from(self.config.max_refinements) {
            return Err(PortfolioError::InvalidCheckpoint);
        }
        let emitted = matches!(state.phase, PhaseV1::AwaitOutputs | PhaseV1::Sealed);
        let pending = matches!(
            state.phase,
            PhaseV1::AwaitRefinement(_) | PhaseV1::AwaitOutputs
        );
        let decoder: u64 = self.config.decoder_macs.into_iter().sum();
        let charged = self.config.init_macs
            + u64::from(depth) * self.config.refine_macs[0]
            + if emitted { decoder } else { 0 };
        if state.version != u64::from(depth) + u64::from(emitted)
            || Some(state.remaining_macs) != self.config.budget_macs.checked_sub(charged)
            || (checkpoint.pending_uncertain && !pending)
        {
            return Err(PortfolioError::InvalidCheckpoint);
        }
        let mut acknowledged_counts = state.counts;
        if let PhaseV1::AwaitRefinement(modality) = state.phase {
            let count = &mut acknowledged_counts[modality as usize];
            *count = count
                .checked_sub(1)
                .ok_or(PortfolioError::InvalidCheckpoint)?;
        }
        if (0..4).any(|index| {
            acknowledged_counts[index] == 0
                && state.latent_digests[index] != self.config.latent_digests[index]
        }) {
            return Err(PortfolioError::InvalidCheckpoint);
        }
        match &self.config.policy {
            PolicyV1::Adaptive => {}
            PolicyV1::Clean if depth != 0 => return Err(PortfolioError::InvalidCheckpoint),
            PolicyV1::Clean => {}
            PolicyV1::Committed(plan) => {
                if depth as usize > plan.len() || (emitted && depth as usize != plan.len()) {
                    return Err(PortfolioError::InvalidCheckpoint);
                }
                let mut expected_counts = [0; 4];
                for modality in &plan[..depth as usize] {
                    expected_counts[*modality as usize] += 1;
                }
                if state.counts != expected_counts {
                    return Err(PortfolioError::InvalidCheckpoint);
                }
                if let PhaseV1::AwaitRefinement(modality) = state.phase
                    && plan.get(depth as usize - 1) != Some(&modality)
                {
                    return Err(PortfolioError::InvalidCheckpoint);
                }
            }
        }
        match (state.phase, checkpoint.outputs) {
            (PhaseV1::Sealed, Some(outputs)) if !outputs.into_iter().any(Digest32::is_zero) => {}
            (PhaseV1::Ready | PhaseV1::AwaitRefinement(_) | PhaseV1::AwaitOutputs, None) => {}
            _ => return Err(PortfolioError::InvalidCheckpoint),
        }
        self.state = state;
        self.output_digests = checkpoint.outputs;
        self.pending_uncertain = checkpoint.pending_uncertain;
        Ok(())
    }
}

#[cfg(test)]
#[path = "modality_portfolio_cost_tests.rs"]
mod tests;
