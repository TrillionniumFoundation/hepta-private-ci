//! One real Prompt/Context result shared by both canonical owner stages.
//!
//! The handle retains immutable bytes and a weak reference to the original
//! writer. It cannot select a model, grant use authority, or renew a run budget.

use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;

use super::*;

#[path = "prompt_runtime_memory_plan.rs"]
mod memory_plan;

/// Read capability for the same owner's actual portfolio and Context V2 bytes.
/// There is no public receipt constructor or deserialization path.
#[derive(Clone)]
pub struct AgentdCurrentPromptContextV1 {
    owner: Weak<AgentdPromptPipelineOwner>,
    bound: Arc<BoundPromptContext>,
    memory_turn: Option<Arc<memory_plan::CanonicalMemoryTurnPlan>>,
}

struct BoundPromptContext {
    run_id: StableId,
    snapshot_digest: Digest32,
    objective_digest: Digest32,
    observation: AgentdCurrentPromptCompilationV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct PromptContextObservation {
    source: AgentdCurrentPromptContextV1,
    deadline_ms: u64,
}

impl AgentdPromptPipelineOwner {
    /// Bind an actual compilation to a host-owned canonical request. Binding
    /// does not stage bytes, execute a model, or authenticate a caller's run.
    pub fn canonical_context_source(
        self: &Arc<Self>,
        request: &CanonicalIntelligenceRunRequestV1,
        observation: AgentdCurrentPromptCompilationV1,
    ) -> Result<AgentdCurrentPromptContextV1, AgentdPromptPipelineError> {
        if observation.portfolio.objective_digest != request.snapshot.objective_digest() {
            return Err(rejected("prompt objective differs from canonical request"));
        }
        observation.require_current(self, &observation.exercise)?;
        Ok(AgentdCurrentPromptContextV1 {
            owner: Arc::downgrade(self),
            bound: Arc::new(BoundPromptContext {
                run_id: request.run_id.clone(),
                snapshot_digest: request.snapshot.digest(),
                objective_digest: request.snapshot.objective_digest(),
                observation,
            }),
            memory_turn: None,
        })
    }
}

impl AgentdCurrentPromptContextV1 {
    /// Exact historical output of this original Prompt writer. Reading these
    /// bytes grants no currentness or use authority; staging and final-use
    /// checks remain mandatory against the retained owner and prepared run.
    pub fn compilation(&self) -> &PromptRegistryCompiledContextV2 {
        self.bound.observation.compilation()
    }

    pub(crate) fn observe(
        &self,
        input: &CanonicalPortInputV1,
        deadline_ms: u64,
    ) -> Result<PromptContextObservation, AgentdPromptPipelineError> {
        self.require_binding(input, CanonicalStageV1::PromptPortfolioBuilt)?;
        let observed = PromptContextObservation {
            source: self.clone(),
            deadline_ms,
        };
        observed.revalidate()?;
        Ok(observed)
    }

    fn require_binding(
        &self,
        input: &CanonicalPortInputV1,
        stage: CanonicalStageV1,
    ) -> Result<(), AgentdPromptPipelineError> {
        if input.stage != stage
            || input.run_id != self.bound.run_id
            || input.snapshot_digest != self.bound.snapshot_digest
            || input.objective_digest != self.bound.objective_digest
        {
            return Err(rejected("prompt canonical run binding changed"));
        }
        Ok(())
    }

    fn exercise_at(
        &self,
        deadline_ms: u64,
    ) -> Result<PromptExerciseRequestV1, AgentdPromptPipelineError> {
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .ok()
            .and_then(|value| u64::try_from(value.as_millis()).ok())
            .ok_or_else(|| rejected("prompt canonical clock unavailable"))?;
        if now >= deadline_ms {
            return Err(rejected("prompt canonical deadline expired"));
        }
        let mut exercise = self.bound.observation.exercise.clone();
        exercise.now_unix_ms = now;
        Ok(exercise)
    }

    /// Stage the exact result after the original runner has prepared it. The
    /// requested deadline is the runner's existing deadline, never a new one.
    /// The original registry lock remains held through the runtime write.
    pub fn stage_for_prepared(
        &self,
        prepared: &crate::PreparedAgentdIntelligenceRunV1,
        thread_id: &str,
        turn_id: &str,
        model: &str,
    ) -> Result<PromptRuntimeStageDisposition, AgentdPromptPipelineError> {
        self.stage_for_prepared_with_recovery(prepared, thread_id, turn_id, model, None)
    }

    fn stage_for_prepared_with_recovery(
        &self,
        prepared: &crate::PreparedAgentdIntelligenceRunV1,
        thread_id: &str,
        turn_id: &str,
        model: &str,
        recovery: Option<CanonicalRecoveryDraft>,
    ) -> Result<PromptRuntimeStageDisposition, AgentdPromptPipelineError> {
        let (envelope, deadline_ms) = prepared
            .original_context_binding()
            .ok_or_else(|| rejected("prepared run envelope or private context binding changed"))?;
        let compiled = self.bound.observation.compilation();
        if envelope.run_id != self.bound.run_id
            || envelope.snapshot_digest != self.bound.snapshot_digest
            || envelope.objective_digest != self.bound.objective_digest
            || envelope.prompt_receipt_digest != compiled.portfolio_receipt_digest
            || envelope.context_receipt_digest != compiled.delivery_set_digest
            || envelope.authority.grants_any()
        {
            return Err(rejected(
                "prepared prompt/context differs from original compilation",
            ));
        }
        let owner = self
            .owner
            .upgrade()
            .ok_or_else(|| rejected("prompt owner retired"))?;
        self.bound.observation.require_owner(&owner)?;
        let registry = owner.registry.try_lock().map_err(|error| match error {
            TryLockError::Poisoned(_) => AgentdPromptPipelineError::StatePoisoned,
            TryLockError::WouldBlock => rejected("prompt registry owner is busy"),
        })?;
        let exercise = self.exercise_at(deadline_ms)?;
        self.bound
            .observation
            .require_exercisable(&registry, &exercise)?;
        owner
            .runtime
            .stage_compiled_prompt_context_with_recovery(
                thread_id,
                turn_id,
                model,
                deadline_ms,
                compiled,
                recovery,
            )
            .map_err(AgentdPromptPipelineError::Stage)
    }
}

impl PromptContextObservation {
    pub(crate) fn matches_prepared(
        &self,
        envelope: &codex_hepta_intelligence::IntelligenceHostEnvelopeV1,
        deadline_ms: u64,
    ) -> bool {
        let compiled = self.source.bound.observation.compilation();
        self.deadline_ms == deadline_ms
            && envelope.run_id == self.source.bound.run_id
            && envelope.snapshot_digest == self.source.bound.snapshot_digest
            && envelope.objective_digest == self.source.bound.objective_digest
            && envelope.prompt_receipt_digest == compiled.portfolio_receipt_digest
            && envelope.context_receipt_digest == compiled.delivery_set_digest
            && !envelope.authority.grants_any()
    }

    pub(crate) fn portfolio_digest(&self) -> Digest32 {
        self.source
            .bound
            .observation
            .compilation()
            .portfolio_receipt_digest
    }

    pub(crate) fn context_digest(
        &self,
        input: &CanonicalPortInputV1,
    ) -> Result<Digest32, AgentdPromptPipelineError> {
        self.source
            .require_binding(input, CanonicalStageV1::ContextCompiled)?;
        self.revalidate()?;
        Ok(self
            .source
            .bound
            .observation
            .compilation()
            .delivery_set_digest)
    }

    pub(crate) fn revalidate(&self) -> Result<(), AgentdPromptPipelineError> {
        let owner = self
            .source
            .owner
            .upgrade()
            .ok_or_else(|| rejected("prompt owner retired"))?;
        let exercise = self.source.exercise_at(self.deadline_ms)?;
        self.source
            .bound
            .observation
            .require_current(&owner, &exercise)
    }
}

fn rejected(message: &str) -> AgentdPromptPipelineError {
    AgentdPromptPipelineError::CandidateSource(message.to_owned())
}
