//! The existing authenticated Agentd transport is the only caller of this port.
use super::*;
use crate::CodexEffectBinding;
use crate::CodexEffectDecision;
use crate::CodexEffectReceipt;

impl AgentdClient {
    /// Read an exact durable decision. A result is never a fresh send permit,
    /// and None does not prove that the effect did not enter.
    pub async fn run_effect_status(
        &self,
        binding: CodexEffectBinding,
    ) -> Result<Option<CodexEffectReceipt>, AgentdError> {
        binding.validate().map_err(AgentdError::Invalid)?;
        let response = self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: crate::AgentdMethod::RunEffectStatus {
                    binding: binding.clone(),
                },
            })
            .await?;
        let AgentdPayload::CodexEffectStatus { receipt } = response.payload else {
            return unexpected(response.payload);
        };
        if let Some(receipt) = &receipt {
            let valid_reason = match receipt.decision {
                CodexEffectDecision::Entered => receipt.reason.is_none(),
                CodexEffectDecision::AbortedBeforeEffect => {
                    receipt.reason.as_ref().is_some_and(|reason| {
                        !reason.trim().is_empty() && reason.len() <= 512 && !reason.contains('\0')
                    })
                }
            };
            if receipt.binding != binding
                || receipt.owner_revision != binding.expected_revision + 1
                || !receipt.idempotent
                || !valid_reason
            {
                return Err(AgentdError::Protocol(
                    "Codex effect status binding mismatch".to_string(),
                ));
            }
        }
        Ok(receipt)
    }

    /// Read the durable winner at one exact revision of the prepared owner.
    /// State is not a terminal ACK; None never proves that no commit occurred.
    pub async fn run_revision_status(
        &self,
        binding: CodexEffectBinding,
        expected_revision: u64,
    ) -> Result<Option<codex_hepta_agent_protocol::CodexRunRevisionReceipt>, AgentdError> {
        binding.validate().map_err(AgentdError::Invalid)?;
        let next_revision = expected_revision
            .checked_add(1)
            .filter(|_| expected_revision != 0)
            .ok_or_else(|| AgentdError::Invalid("invalid revision query".to_string()))?;
        let response = self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: crate::AgentdMethod::RunRevisionStatus {
                    binding: binding.clone(),
                    expected_revision,
                },
            })
            .await?;
        let AgentdPayload::CodexRevisionStatus { revision } = response.payload else {
            return unexpected(response.payload);
        };
        if let Some(value) = &revision {
            let receipt = &value.receipt;
            let owner = &value.owner;
            let winner_matches = match value.winner {
                codex_hepta_agent_protocol::CodexRunRevisionWinner::State => {
                    !receipt.terminal_observed
                        && matches!(
                            receipt.phase,
                            AgentRunPhase::Cancelling | AgentRunPhase::Indeterminate
                        )
                }
                codex_hepta_agent_protocol::CodexRunRevisionWinner::Observation {
                    phase,
                    terminal_observed,
                } => {
                    receipt.phase == phase
                        && receipt.terminal_observed == terminal_observed
                        && if terminal_observed {
                            matches!(
                                phase,
                                AgentRunPhase::Cancelled
                                    | AgentRunPhase::Succeeded
                                    | AgentRunPhase::Failed
                            )
                        } else {
                            phase == AgentRunPhase::Indeterminate
                        }
                }
            };
            if value.binding != binding
                || value.expected_revision != expected_revision
                || value.incarnation == 0
                || !receipt.idempotent
                || receipt.revision != next_revision
                || receipt.run_id != binding.run_id
                || receipt.generation != binding.generation
                || receipt.context_digest.as_ref() != Some(&binding.context_digest)
                || receipt.compilation_receipt_digest.as_ref()
                    != Some(&binding.compilation_receipt_digest)
                || owner.run_id != binding.run_id
                || owner.generation != binding.generation
                || owner.authority_epoch == 0
                || owner.authority_epoch != receipt.authority_epoch
                || owner.fence_digest != receipt.fence_digest
                || owner.deadline_ms == 0
                || owner.deadline_ms != receipt.deadline_ms
                || !winner_matches
            {
                return Err(AgentdError::Protocol(
                    "Codex revision status binding mismatch".to_string(),
                ));
            }
        }
        Ok(revision)
    }

    pub async fn run_enter_effect(
        &self,
        binding: CodexEffectBinding,
    ) -> Result<CodexEffectReceipt, AgentdError> {
        self.codex_effect(binding, /*reason*/ None).await
    }

    pub async fn run_abort_before_effect(
        &self,
        binding: CodexEffectBinding,
        reason: String,
    ) -> Result<CodexEffectReceipt, AgentdError> {
        self.codex_effect(binding, Some(reason)).await
    }

    async fn codex_effect(
        &self,
        binding: CodexEffectBinding,
        reason: Option<String>,
    ) -> Result<CodexEffectReceipt, AgentdError> {
        binding.validate().map_err(AgentdError::Invalid)?;
        // Transport retains the immutable process spawn; the binding retains the
        // current lifecycle generation from the handoff. The owner checks that
        // generation before it issues or replays a decision.
        let decision = if reason.is_some() {
            CodexEffectDecision::AbortedBeforeEffect
        } else {
            CodexEffectDecision::Entered
        };
        let method = match &reason {
            Some(reason) => crate::AgentdMethod::RunAbortBeforeEffect {
                binding: binding.clone(),
                reason: reason.clone(),
            },
            None => crate::AgentdMethod::RunEnterEffect {
                binding: binding.clone(),
            },
        };
        let response = self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method,
            })
            .await?;
        let AgentdPayload::CodexEffect(receipt) = response.payload else {
            return unexpected(response.payload);
        };
        if receipt.binding != binding
            || receipt.decision != decision
            || receipt.reason != reason
            || receipt.owner_revision != binding.expected_revision + 1
        {
            return Err(AgentdError::Protocol(
                "Codex effect acknowledgement binding mismatch".to_string(),
            ));
        }
        Ok(receipt)
    }
}
