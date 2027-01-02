//! Exact Context V2 results from the retained Prompt owner.
//!
//! Readback carries actual realization bytes and measured token receipts. It
//! grants no model CURRENT or use authority. Staging retains the registry guard
//! through the existing runtime write, after rechecking the original producer.

use std::sync::TryLockError;
use std::sync::Weak;

use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_prompt_optimizer::canonical::PromptExerciseActionV1;
use codex_hepta_prompt_optimizer::canonical::exercise_v1;

use super::*;

#[path = "prompt_runtime_canonical.rs"]
mod canonical;
pub use canonical::AgentdCurrentPromptContextV1;
pub(crate) use canonical::PromptContextObservation;

/// An immutable compilation by one incarnation of the existing Prompt owner.
/// This observation does not keep either authoritative writer alive.
pub struct AgentdCurrentPromptCompilationV1 {
    incarnation: Weak<()>,
    registry: PromptRegistryCurrentV1,
    compiled: PromptRegistryCompiledContextV2,
    portfolio: SelectedPromptPortfolioV1,
    observed_unix_ms: u64,
    exercise: PromptExerciseRequestV1,
    canonical_text_v3: bool,
}

impl AgentdCurrentPromptCompilationV1 {
    /// Historical bytes and receipts. Revalidate separately at each current-use
    /// boundary; this accessor grants no currentness or execution authority.
    #[must_use]
    pub fn compilation(&self) -> &PromptRegistryCompiledContextV2 {
        &self.compiled
    }

    pub fn require_current(
        &self,
        owner: &AgentdPromptPipelineOwner,
        exercise: &PromptExerciseRequestV1,
    ) -> Result<(), AgentdPromptPipelineError> {
        self.require_owner(owner)?;
        let registry = owner.registry.try_lock().map_err(|error| match error {
            TryLockError::Poisoned(_) => AgentdPromptPipelineError::StatePoisoned,
            TryLockError::WouldBlock => AgentdPromptPipelineError::CandidateSource(
                "prompt registry owner is busy".to_string(),
            ),
        })?;
        self.require_exercisable(&registry, exercise)
    }

    fn require_exercisable(
        &self,
        owner: &DurablePromptRegistry,
        request: &PromptExerciseRequestV1,
    ) -> Result<(), AgentdPromptPipelineError> {
        self.require_registry(registry_view(owner)?)?;
        if request.now_unix_ms < self.observed_unix_ms {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt exercise clock predates compilation".to_string(),
            ));
        }
        let registry = owner
            .registry()
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
        let decision = exercise_v1(registry, &self.portfolio, request.clone())
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(format!("{error:?}")))?;
        if !matches!(
            decision.decision,
            PromptExerciseActionV1::Exercise | PromptExerciseActionV1::NoIntervention
        ) {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt portfolio is not exercisable".to_string(),
            ));
        }
        Ok(())
    }

    fn require_owner(
        &self,
        owner: &AgentdPromptPipelineOwner,
    ) -> Result<(), AgentdPromptPipelineError> {
        if self.incarnation.strong_count() == 0
            || !Weak::ptr_eq(&self.incarnation, &Arc::downgrade(&owner.incarnation))
        {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt compilation owner retired or replaced".to_string(),
            ));
        }
        Ok(())
    }

    fn require_registry(
        &self,
        current: PromptRegistryCurrentV1,
    ) -> Result<(), AgentdPromptPipelineError> {
        if self.registry != current {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt registry changed after compilation".to_string(),
            ));
        }
        Ok(())
    }
}

fn registry_view(
    owner: &DurablePromptRegistry,
) -> Result<PromptRegistryCurrentV1, AgentdPromptPipelineError> {
    let registry = owner
        .registry()
        .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
    Ok(PromptRegistryCurrentV1 {
        revision: registry.revision(),
        lifecycle_frontier: registry.lifecycle_frontier(),
        revocation_frontier: registry.revocation_frontier(),
        snapshot_digest: registry.snapshot_digest(),
    })
}

impl AgentdPromptPipelineOwner {
    /// Explicit UTF-8 Context serialization for the real generation-tokenizer
    /// path. The binary V2 entry remains unchanged. Both paths retain the same
    /// original registry writer and exercise checks, and neither stages a turn.
    pub fn compile_current_text_context(
        &self,
        portfolio: &SelectedPromptPortfolioV1,
        exercise_request: &PromptExerciseRequestV1,
        compilation_request: PromptRegistryCompilationRequestV2,
        tokenizer: &impl ExactTokenizerV2,
    ) -> Result<AgentdCurrentPromptCompilationV1, AgentdPromptPipelineError> {
        let registry = self
            .registry
            .lock()
            .map_err(|_| AgentdPromptPipelineError::StatePoisoned)?;
        let before = registry_view(&registry)?;
        let compiled = codex_hepta_intelligence::compile_prompt_registry_text_v3(
            &registry,
            portfolio,
            exercise_request,
            compilation_request,
            tokenizer,
        )
        .map_err(|error| AgentdPromptPipelineError::Compilation(error.to_string()))?;
        let observation = AgentdCurrentPromptCompilationV1 {
            incarnation: Arc::downgrade(&self.incarnation),
            registry: before,
            compiled,
            portfolio: portfolio.clone(),
            observed_unix_ms: exercise_request.now_unix_ms,
            exercise: exercise_request.clone(),
            canonical_text_v3: true,
        };
        observation.require_registry(registry_view(&registry)?)?;
        Ok(observation)
    }

    /// Compile the actual selected portfolio against this owner's registry and
    /// exact tokenizer, without staging a turn or invoking a model. The host
    /// retains responsibility for model selection and admission.
    pub fn compile_current_context(
        &self,
        portfolio: &SelectedPromptPortfolioV1,
        exercise_request: &PromptExerciseRequestV1,
        compilation_request: PromptRegistryCompilationRequestV2,
        tokenizer: &impl ExactTokenizerV2,
    ) -> Result<AgentdCurrentPromptCompilationV1, AgentdPromptPipelineError> {
        let registry = self
            .registry
            .lock()
            .map_err(|_| AgentdPromptPipelineError::StatePoisoned)?;
        let before = registry_view(&registry)?;
        let compiled = compile_prompt_registry_v2(
            &registry,
            portfolio,
            exercise_request,
            compilation_request,
            tokenizer,
        )
        .map_err(|error| AgentdPromptPipelineError::Compilation(error.to_string()))?;
        let observation = AgentdCurrentPromptCompilationV1 {
            incarnation: Arc::downgrade(&self.incarnation),
            registry: before,
            compiled,
            portfolio: portfolio.clone(),
            observed_unix_ms: exercise_request.now_unix_ms,
            exercise: exercise_request.clone(),
            canonical_text_v3: false,
        };
        observation.require_registry(registry_view(&registry)?)?;
        Ok(observation)
    }

    /// Revalidate the exact producer and registry, then stage through the
    /// original runtime writer while retaining the registry lock.
    pub fn stage_current_context(
        &self,
        thread_id: &str,
        turn_id: &str,
        model: &str,
        requested_deadline_ms: u64,
        observation: &AgentdCurrentPromptCompilationV1,
        exercise: &PromptExerciseRequestV1,
    ) -> Result<PromptRuntimeStageDisposition, AgentdPromptPipelineError> {
        observation.require_owner(self)?;
        let registry = self
            .registry
            .lock()
            .map_err(|_| AgentdPromptPipelineError::StatePoisoned)?;
        observation.require_exercisable(&registry, exercise)?;
        self.runtime
            .stage_compiled_prompt_context(
                thread_id,
                turn_id,
                model,
                requested_deadline_ms,
                &observation.compiled,
            )
            .map_err(AgentdPromptPipelineError::Stage)
    }
}
