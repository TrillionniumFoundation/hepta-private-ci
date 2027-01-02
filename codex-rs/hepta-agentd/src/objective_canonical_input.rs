//! Borrowed Objective inputs from the actual signed publication path.
//!
//! The Objective runtime originates this view after authentication,
//! durable publication/readback and the existing current-trust check. It does
//! not grant use authority or certify any other owner's current inputs. The
//! admission context belongs to this authenticated submission attempt; later
//! use still requires the original live RunStart and canonical owner fences.
//! Its bounded provider worker may retain an immutable owned copy; that copy
//! cannot renew the submission deadline or establish current use authority.
//! It retains the same Agentd Prompt owner for fresh read-only observations.

use std::sync::Arc;

use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveCompileReceipt;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;

use crate::AgentdPromptPipelineError;
use crate::AgentdPromptPipelineOwner;
use crate::PromptRegistryCurrentV1;

/// Exact owner-selected Objective material for the canonical provider call.
/// The private borrowed fields have no wire, deserialization or public factory.
pub struct AgentdPublishedObjectiveInputV1<'a> {
    pub(super) record: &'a RunStartRecordV1,
    pub(super) source: &'a ObjectiveSourceEnvelopeV1,
    pub(super) profile: &'a ObjectiveAdmissionProfileV1,
    pub(super) context: &'a ObjectiveAdmissionContextV1,
    pub(super) publication: &'a RunStartAppendReceipt,
    pub(super) compiled: &'a ObjectiveCompileReceipt,
    pub(super) prompt_owner: &'a Arc<AgentdPromptPipelineOwner>,
    pub(super) memory_owner: Option<&'a std::sync::Weak<crate::AgentdState>>,
}

impl AgentdPublishedObjectiveInputV1<'_> {
    pub(crate) fn run_start_view<'a>(
        &'a self,
        identity: &'a crate::AgentdIdentity,
    ) -> Result<crate::AgentdPublishedRunStartV1<'a>, crate::AgentdError> {
        crate::AgentdPublishedRunStartV1::from_canonical_publication(identity, self)
    }

    pub(crate) fn original_memory_owner(
        &self,
    ) -> Result<std::sync::Weak<crate::AgentdState>, crate::AgentdError> {
        self.memory_owner.cloned().ok_or_else(|| {
            crate::AgentdError::Protocol(
                "original Objective control owner is unavailable".to_owned(),
            )
        })
    }

    pub(crate) fn to_owned_work(&self) -> super::AgentdPublishedObjectiveWorkV1 {
        AgentdPublishedObjectiveWorkV1 {
            record: self.record.clone(),
            source: self.source.clone(),
            profile: self.profile.clone(),
            context: self.context.clone(),
            publication: self.publication.clone(),
            compiled: self.compiled.clone(),
            prompt_owner: Arc::clone(self.prompt_owner),
            memory_owner: self.memory_owner.cloned(),
        }
    }

    /// Read candidates before a run or Context exists, through this signed
    /// submission's original daemon. No future approved-context value is used.
    pub fn initial_memory_source(
        &self,
    ) -> Result<crate::AgentdInitialMemorySourceV1, crate::AgentdError> {
        let owner = self.memory_owner.cloned().ok_or_else(|| {
            crate::AgentdError::Protocol(
                "original Objective control owner is unavailable".to_string(),
            )
        })?;
        crate::AgentdInitialMemorySourceV1::from_publication(owner, self.record, self.publication)
    }

    pub fn record(&self) -> &RunStartRecordV1 {
        self.record
    }

    pub fn source(&self) -> &ObjectiveSourceEnvelopeV1 {
        self.source
    }

    pub fn profile(&self) -> &ObjectiveAdmissionProfileV1 {
        self.profile
    }

    pub fn context(&self) -> &ObjectiveAdmissionContextV1 {
        self.context
    }

    pub fn publication(&self) -> &RunStartAppendReceipt {
        self.publication
    }

    /// The actual compiler result retained by the signed publication owner.
    /// Action classes include the compiler's intrinsic abstain and each original
    /// confirmation policy. This is an advisory legality input, not execution
    /// permission, candidate support, task utility or a current model profile.
    pub fn compiled_objective(&self) -> &ObjectiveCompileReceipt {
        self.compiled
    }

    /// Enumerate through this submission's original registry owner. The host
    /// still supplies authenticated scope and generation inputs for selection.
    pub fn enumerate_prompt_candidates(
        &self,
        request: codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1,
    ) -> Result<
        codex_hepta_prompt_optimizer::canonical::EnumeratedPromptCandidatesV1,
        AgentdPromptPipelineError,
    > {
        if request.objective_digest != self.record.snapshot.objective_digest {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt enumeration differs from published objective".to_owned(),
            ));
        }
        self.prompt_owner.enumerate_candidates(request)
    }

    /// Compile through the retained owner, then bind that exact read result to
    /// the same published run. Profiles, portfolio and tokenizer still belong
    /// to their authenticated host producers. This operation stages no bytes.
    pub fn compile_current_prompt_for_canonical(
        &self,
        request: &codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1,
        portfolio: &codex_hepta_prompt_optimizer::canonical::SelectedPromptPortfolioV1,
        exercise: &codex_hepta_prompt_optimizer::canonical::PromptExerciseRequestV1,
        compilation: codex_hepta_intelligence::PromptRegistryCompilationRequestV2,
        tokenizer: &impl codex_hepta_context_compiler::ExactTokenizerV2,
    ) -> Result<crate::AgentdCurrentPromptContextV1, AgentdPromptPipelineError> {
        let published = &self.record.snapshot;
        if request.run_id != published.run_id
            || request.snapshot.objective_digest() != published.objective_digest
            || request.snapshot.authority_epoch() != published.authority_epoch
            || request.snapshot.body_generation().get() != published.generation
        {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt request differs from published RunStart".to_owned(),
            ));
        }
        let observed = self.prompt_owner.compile_current_context(
            portfolio,
            exercise,
            compilation,
            tokenizer,
        )?;
        self.prompt_owner
            .canonical_context_source(request, observed)
    }

    /// Fix this invocation producer's actual request before canonical
    /// preparation consumes its Prompt/Context source. The private capability
    /// retains original bytes, provider labels and publication identity; it
    /// accepts no claimed digest and cannot be attached to an older Prepared.
    /// The host must derive these values from its real request composition.
    pub fn bind_memory_turn_to_current_prompt(
        &self,
        prompt: crate::AgentdCurrentPromptContextV1,
        input: crate::AgentdObjectiveMemoryTurnInputV1,
        provider_id: String,
        model: String,
    ) -> Result<crate::AgentdCurrentPromptContextV1, AgentdPromptPipelineError> {
        prompt.with_original_memory_turn(
            self.prompt_owner,
            self.record,
            self.publication,
            input,
            provider_id,
            model,
        )
    }

    /// Explicit text-profile counterpart for a shared generation tokenizer.
    /// The existing binary compilation entry remains available independently.
    pub fn compile_current_prompt_text_for_canonical(
        &self,
        request: &codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1,
        portfolio: &codex_hepta_prompt_optimizer::canonical::SelectedPromptPortfolioV1,
        exercise: &codex_hepta_prompt_optimizer::canonical::PromptExerciseRequestV1,
        compilation: codex_hepta_intelligence::PromptRegistryCompilationRequestV2,
        tokenizer: &impl codex_hepta_context_compiler::ExactTokenizerV2,
    ) -> Result<crate::AgentdCurrentPromptContextV1, AgentdPromptPipelineError> {
        let published = &self.record.snapshot;
        if request.run_id != published.run_id
            || request.snapshot.objective_digest() != published.objective_digest
            || request.snapshot.authority_epoch() != published.authority_epoch
            || request.snapshot.body_generation().get() != published.generation
        {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt text request differs from published RunStart".to_owned(),
            ));
        }
        let observed = self.prompt_owner.compile_current_text_context(
            portfolio,
            exercise,
            compilation,
            tokenizer,
        )?;
        self.prompt_owner
            .canonical_context_source(request, observed)
    }

    pub(crate) fn require_memory_turn_prompt(
        &self,
        prompt: &crate::AgentdCurrentPromptContextV1,
    ) -> Result<(), AgentdPromptPipelineError> {
        prompt.require_original_memory_turn(self.prompt_owner, self.record, self.publication)
    }

    /// Read the registry retained by this submission's actual Agentd owner.
    /// This observes only its current revision, frontiers and snapshot digest.
    /// It does not select or authorize exposing prompt factors for any scope.
    /// It grants no Context profile, tokenizer, model selection or use authority;
    /// consumers must reacquire current inputs at their final-use boundary.
    pub fn current_prompt_registry(
        &self,
    ) -> Result<PromptRegistryCurrentV1, AgentdPromptPipelineError> {
        self.prompt_owner.current_registry()
    }
}

/// Immutable Objective copies and the same read-only Prompt owner reference.
/// Private fields retain the original Objective construction boundary.
pub(crate) struct AgentdPublishedObjectiveWorkV1 {
    record: RunStartRecordV1,
    source: ObjectiveSourceEnvelopeV1,
    profile: ObjectiveAdmissionProfileV1,
    context: ObjectiveAdmissionContextV1,
    publication: RunStartAppendReceipt,
    compiled: ObjectiveCompileReceipt,
    prompt_owner: Arc<AgentdPromptPipelineOwner>,
    memory_owner: Option<std::sync::Weak<crate::AgentdState>>,
}

impl AgentdPublishedObjectiveWorkV1 {
    pub(crate) fn view(&self) -> AgentdPublishedObjectiveInputV1<'_> {
        AgentdPublishedObjectiveInputV1 {
            record: &self.record,
            source: &self.source,
            profile: &self.profile,
            context: &self.context,
            publication: &self.publication,
            compiled: &self.compiled,
            prompt_owner: &self.prompt_owner,
            memory_owner: self.memory_owner.as_ref(),
        }
    }
}
