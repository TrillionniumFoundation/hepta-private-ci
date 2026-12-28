//! Durable Abort/Enter arbitration inside the existing run coordinator.
#[cfg(test)]
use std::path::Path;
use std::path::PathBuf;

use super::*;
use crate::CodexEffectBinding;
use crate::CodexEffectDecision;
use crate::CodexEffectReceipt;
use crate::codex_effect_journal::CodexEffectJournal;

impl AgentRunCoordinator {
    #[cfg(test)]
    pub(crate) fn effect_journal_bytes_for_test(
        &mut self,
        path: &Path,
    ) -> std::io::Result<Vec<u8>> {
        #[cfg(windows)]
        {
            self.effects
                .as_mut()
                .expect("opened effect frontier for byte comparison")
                .bytes_for_test(path)
        }
        #[cfg(not(windows))]
        {
            std::fs::read(path)
        }
    }

    pub(crate) fn supports_codex_effect_frontier(&self) -> bool {
        self.effects.is_some() || self.effect_path.is_some()
    }

    /// Bind the owner-local file without taking a second writer during construction.
    /// The first run admission must open and validate this frontier before reuse.
    pub(crate) fn configure_effect_frontier(&mut self, path: PathBuf) -> Result<(), AgentRunError> {
        if !path.is_absolute() || self.effects.is_some() || self.effect_path.is_some() {
            return Err(AgentRunError::Conflict);
        }
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return Err(AgentRunError::Conflict);
        }
        self.effect_path = Some(path);
        Ok(())
    }

    pub(super) fn ensure_effect_frontier(&mut self) -> Result<(), AgentRunError> {
        if self.effects.is_none() {
            if let Some(path) = self.effect_path.as_ref() {
                let journal = CodexEffectJournal::open(path, &self.composition.agent_id)?;
                self.install_effect_frontier(journal)?;
            }
        }
        if let Some(effects) = &self.effects {
            effects.validate_current()?;
        }
        Ok(())
    }

    #[cfg(test)]
    pub(crate) fn open_effect_frontier(&mut self, path: &Path) -> Result<(), AgentRunError> {
        if self.effects.is_some() || self.effect_path.is_some() {
            return Err(AgentRunError::Conflict);
        }
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return Err(AgentRunError::Conflict);
        }
        let journal = CodexEffectJournal::open(path, &self.composition.agent_id)?;
        self.install_effect_frontier(journal)?;
        Ok(())
    }

    /// Reconcile a persisted effect decision through the existing owner.
    /// None is an unknown observation, never evidence that no Enter occurred.
    pub(crate) fn codex_effect_status(
        &mut self,
        binding: &CodexEffectBinding,
    ) -> Result<Option<CodexEffectReceipt>, AgentRunError> {
        binding
            .validate()
            .map_err(|_| AgentRunError::InvalidIdentity("Codex effect binding"))?;
        self.ensure_effect_frontier()?;
        self.effects
            .as_ref()
            .ok_or(AgentRunError::EffectFrontierUnavailable)?
            .effect_status(binding)
    }

    pub(crate) fn codex_revision_status(
        &mut self,
        binding: &CodexEffectBinding,
        expected_revision: u64,
    ) -> Result<Option<crate::codex_effect_journal::SavedRevision>, AgentRunError> {
        self.ensure_effect_frontier()?;
        self.effects
            .as_ref()
            .ok_or(AgentRunError::EffectFrontierUnavailable)?
            .revision_status(binding, expected_revision)
    }

    pub(crate) fn decide_codex_effect(
        &mut self,
        now_ms: u64,
        binding: CodexEffectBinding,
        decision: CodexEffectDecision,
        reason: Option<String>,
    ) -> Result<CodexEffectReceipt, AgentRunError> {
        binding
            .validate()
            .map_err(|_| AgentRunError::InvalidIdentity("Codex effect binding"))?;
        // Runtime composition retains the immutable spawn generation. New
        // decisions below bind the actual admitted lifecycle snapshot instead.
        // Exact cold replay never returns a fresh send permit.
        match (decision, reason.as_deref()) {
            (CodexEffectDecision::Entered, None) => {}
            (CodexEffectDecision::AbortedBeforeEffect, Some(reason)) => {
                validate_cancel_reason(reason)?
            }
            _ => return Err(AgentRunError::InvalidTransition),
        }
        self.ensure_effect_frontier()?;
        let effects = self
            .effects
            .as_mut()
            .ok_or(AgentRunError::EffectFrontierUnavailable)?;
        if let Some(receipt) = effects.replay(&binding, decision, reason.as_deref())? {
            return Ok(receipt);
        }
        let current = self
            .runs
            .get(&binding.run_id)
            .ok_or(AgentRunError::RunNotFound)?;
        require_revision(current, binding.expected_revision)?;
        if current.phase != RunPhase::ContextAttached
            || current.snapshot.generation != binding.generation
            || current.context_digest.as_ref() != Some(&binding.context_digest)
            || current.compilation_receipt_digest.as_ref()
                != Some(&binding.compilation_receipt_digest)
        {
            return Err(AgentRunError::MixedSnapshot);
        }
        let mut next = current.clone();
        match decision {
            CodexEffectDecision::Entered => {
                if !self.accepting_runs {
                    return Err(AgentRunError::AdmissionClosed);
                }
                require_live_deadline(current, now_ms)?;
                next.phase = RunPhase::Dispatched;
            }
            CodexEffectDecision::AbortedBeforeEffect => {
                // No Enter has been durably issued and ContextAttached is
                // still current. This owner fact, NOT a client digest/boolean,
                // is the negative proof. Aborting remains possible after expiry.
                next.phase = RunPhase::Cancelled;
                next.pre_effect_aborted = true;
                next.cancel_reason = reason.clone();
                next.cancel_ack_deadline_ms = None;
            }
        }
        advance_revision(&mut next)?;
        let receipt = CodexEffectReceipt {
            binding,
            decision,
            reason,
            owner_revision: next.revision,
            idempotent: false,
        };
        effects.commit(&receipt, /*legacy*/ false, &next)?;
        // No fallible operation between durable decision and owner publication.
        self.runs.insert(receipt.binding.run_id.clone(), next);
        Ok(receipt)
    }
}

#[cfg(test)]
#[path = "codex_effect_owner_tests.rs"]
mod tests;
