//! Cold projection after original RunStart, Prompt and provider-evidence joins.
//! No policy callback, Core turn, external effect, Memory read or learning event
//! is executed. The original synchronous writer locks are never held over I/O.

use super::*;
use codex_hepta_learning_ledger::DurableRunStartJournal;

impl AgentdState {
    pub(crate) fn canonical_prompt_recovery_candidates(
        &self,
        journal: &DurableRunStartJournal,
    ) -> Result<Vec<crate::prompt_runtime::CanonicalProviderRecovery>, AgentdError> {
        let history = self
            .prompt_pipeline
            .runtime_owner()
            .canonical_dispatched_runs()
            .map_err(|error| {
                AgentdError::Protocol(format!("canonical Prompt recovery: {error}"))
            })?;
        let mut checkpoints = Vec::with_capacity(history.len());
        for observed in history {
            let run_id = observed.run_id().map_err(|error| {
                AgentdError::Protocol(format!("canonical recovery identity: {error}"))
            })?;
            let record = journal
                .get(&run_id)
                .map_err(|error| {
                    AgentdError::Protocol(format!("canonical recovery publication: {error}"))
                })?
                .ok_or_else(|| {
                    AgentdError::Protocol("canonical recovery publication is absent".to_owned())
                })?;
            let publication = journal
                .publication_receipt(&run_id)
                .map_err(|error| {
                    AgentdError::Protocol(format!("canonical recovery receipt: {error}"))
                })?
                .ok_or_else(|| {
                    AgentdError::Protocol("canonical recovery receipt is absent".to_owned())
                })?;
            checkpoints.push(
                observed
                    .bind_publication(record, &publication)
                    .map_err(|error| {
                        AgentdError::Protocol(format!(
                            "canonical recovery owners disagree: {error}"
                        ))
                    })?,
            );
        }
        Ok(checkpoints)
    }

    pub(crate) async fn recover_canonical_prompt_runs(
        &self,
        candidates: Vec<crate::prompt_runtime::CanonicalProviderRecovery>,
    ) -> Result<usize, AgentdError> {
        if candidates.is_empty() {
            return Ok(0);
        }
        // Reuse the original AuthBus host's existing evidence handle at the
        // same Agentd home. Recovery opens no second store and writes no intent.
        let original = crate::authbus_ingress::attached(self)?;
        let mut checkpoints = Vec::with_capacity(candidates.len());
        for candidate in candidates {
            checkpoints.push(
                candidate
                    .verify_provider_evidence(&original.evidence)
                    .await
                    .map_err(|error| {
                        AgentdError::Protocol(format!(
                            "canonical recovery provider evidence disagrees: {error}"
                        ))
                    })?,
            );
        }
        // Current send authorization is intentionally irrelevant to a historical
        // observation: expiry or a new daemon generation must not erase unknown
        // earlier effects. The original coordinator never redispatches recovery.
        let mut runs = self
            .runs
            .lock()
            .map_err(|_| AgentdError::Protocol("run coordinator mutex is poisoned".to_owned()))?;
        let mut restored = 0usize;
        for checkpoint in checkpoints {
            let result = runs
                .recover_canonical_checkpoint(checkpoint)
                .map_err(run_error)?;
            if !result.idempotent {
                restored += 1;
            }
        }
        Ok(restored)
    }
}
