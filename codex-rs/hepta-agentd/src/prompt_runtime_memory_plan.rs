//! Request bytes retained before the original canonical preparation. This is
//! a capability of the original Prompt writer, not a caller-supplied receipt.

use std::fmt;

use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_protocol::models::ContentItem;
use serde_json::Value;

use crate::AgentdObjectiveMemoryTurnInputV1;
use crate::PreparedAgentdIntelligenceRunV1;

use super::*;

pub(super) struct CanonicalMemoryTurnPlan {
    input: AgentdObjectiveMemoryTurnInputV1,
    provider_id: String,
    model: String,
    record: RunStartRecordV1,
    publication: RunStartAppendReceipt,
}

impl fmt::Debug for AgentdCurrentPromptContextV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("AgentdCurrentPromptContextV1")
            .field("run_id", &self.bound.run_id)
            .field("snapshot_digest", &self.bound.snapshot_digest)
            .field("has_original_memory_turn", &self.memory_turn.is_some())
            .finish_non_exhaustive()
    }
}

impl PartialEq for AgentdCurrentPromptContextV1 {
    fn eq(&self, other: &Self) -> bool {
        Weak::ptr_eq(&self.owner, &other.owner)
            && Arc::ptr_eq(&self.bound, &other.bound)
            && match (&self.memory_turn, &other.memory_turn) {
                (None, None) => true,
                (Some(left), Some(right)) => Arc::ptr_eq(left, right),
                _ => false,
            }
    }
}

impl Eq for AgentdCurrentPromptContextV1 {}

impl AgentdCurrentPromptContextV1 {
    pub(crate) fn with_original_memory_turn(
        mut self,
        owner: &Arc<AgentdPromptPipelineOwner>,
        record: &RunStartRecordV1,
        publication: &RunStartAppendReceipt,
        input: AgentdObjectiveMemoryTurnInputV1,
        provider_id: String,
        model: String,
    ) -> Result<Self, AgentdPromptPipelineError> {
        if self.memory_turn.is_some()
            || !self.bound.observation.canonical_text_v3
            || !Weak::ptr_eq(&self.owner, &Arc::downgrade(owner))
            || self.bound.run_id != record.snapshot.run_id
            || self.bound.objective_digest != record.snapshot.objective_digest
            || input.user_text.is_empty()
            || input.user_text.len() > 32 * 1024
            || input.memory_query.is_empty()
            || input.memory_query.len() > 2048
            || !(1..=4).contains(&input.memory_limit)
            || provider_id.is_empty()
            || provider_id.len() > 256
            || model.is_empty()
            || model.len() > 256
        {
            return Err(rejected(
                "original canonical text request plan is absent, replaced or out of bounds",
            ));
        }
        let compiled = self.bound.observation.compilation();
        compiled
            .validate()
            .map_err(|error| AgentdPromptPipelineError::Compilation(error.to_string()))?;
        if compiled.model_profile.provider_id_digest != Digest32::of_bytes(provider_id.as_bytes())
            || compiled.model_profile.provider_model_digest != Digest32::of_bytes(model.as_bytes())
            || compiled.selected_deliveries.is_empty()
            || compiled.selected_deliveries.iter().any(|delivery| {
                delivery.binding.role != PromptRoleV2::DeveloperInstruction
                    || delivery.payload.is_empty()
                    || std::str::from_utf8(&delivery.payload).is_err()
            })
        {
            return Err(rejected(
                "canonical plan differs from its original provider/profile or Prompt role",
            ));
        }
        self.bound
            .observation
            .require_current(owner, &self.bound.observation.exercise)?;
        self.memory_turn = Some(Arc::new(CanonicalMemoryTurnPlan {
            input,
            provider_id,
            model,
            record: record.clone(),
            publication: publication.clone(),
        }));
        Ok(self)
    }

    pub(crate) fn require_original_memory_turn(
        &self,
        owner: &Arc<AgentdPromptPipelineOwner>,
        record: &RunStartRecordV1,
        publication: &RunStartAppendReceipt,
    ) -> Result<(), AgentdPromptPipelineError> {
        if !Weak::ptr_eq(&self.owner, &Arc::downgrade(owner)) {
            return Err(rejected(
                "canonical turn plan belongs to another Prompt writer",
            ));
        }
        self.require_publication(record, publication)?;
        self.bound
            .observation
            .require_current(owner, &self.bound.observation.exercise)
    }

    fn require_publication(
        &self,
        record: &RunStartRecordV1,
        publication: &RunStartAppendReceipt,
    ) -> Result<&CanonicalMemoryTurnPlan, AgentdPromptPipelineError> {
        let plan = self.memory_turn.as_deref().ok_or_else(|| {
            rejected("no original request plan was retained before canonical preparation")
        })?;
        if &plan.record != record
            || plan.publication.record_digest != publication.record_digest
            || plan.publication.chain_digest != publication.chain_digest
            || plan.publication.sequence != publication.sequence
            || plan.publication.disposition != publication.disposition
        {
            return Err(rejected(
                "canonical request plan belongs to a different original publication",
            ));
        }
        Ok(plan)
    }
}

impl PromptContextObservation {
    /// Observe the actual prepared Prompt of this exact signed publication.
    /// The returned original bound is not a replacement Prompt or a renewal.
    pub(crate) fn require_memory_policy_source(
        &self,
        record: &RunStartRecordV1,
        publication_digest: Digest32,
        publication_sequence: u64,
        publication_chain_digest: Digest32,
    ) -> Result<(u64, u64), AgentdPromptPipelineError> {
        let plan =
            self.source.memory_turn.as_deref().ok_or_else(|| {
                rejected("canonical policy lacks the original prepared Prompt plan")
            })?;
        if &plan.record != record
            || plan.publication.record_digest != publication_digest
            || plan.publication.sequence != publication_sequence
            || plan.publication.chain_digest != publication_chain_digest
            || self.source.bound.run_id != record.snapshot.run_id
            || self.compiled().compiled.receipt().objective_digest()
                != record.snapshot.objective_digest
        {
            return Err(rejected(
                "canonical policy names another original signed run publication",
            ));
        }
        self.revalidate()?;
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .ok()
            .and_then(|value| u64::try_from(value.as_millis()).ok())
            .ok_or_else(|| rejected("the original Prompt clock is unavailable"))?;
        let mut deadline = self
            .deadline_ms
            .min(record.admission.deadline_unix_micros / 1_000)
            .min(record.authentication.expires_at_ms);
        for delivery in &self.compiled().selected_deliveries {
            if let Some(expires) = delivery.binding.expires_unix_ms {
                deadline = deadline.min(expires);
            }
        }
        if now >= deadline {
            return Err(rejected(
                "the original Prompt or signed run deadline elapsed",
            ));
        }
        Ok((now, deadline))
    }

    /// Match only the historical selected DeveloperInstruction bytes. This
    /// structural check grants no currentness or send authority; callers also
    /// need the original runtime dispatch and the complete physical body proof.
    pub(crate) fn require_selected_developer_content(
        &self,
        input: &[Value],
    ) -> Result<(), AgentdPromptPipelineError> {
        let expected: Vec<Value> = self
            .compiled()
            .selected_deliveries
            .iter()
            .map(|delivery| {
                if delivery.binding.role != PromptRoleV2::DeveloperInstruction {
                    return Err(rejected(
                        "original selected Prompt role is not DeveloperInstruction",
                    ));
                }
                let text = std::str::from_utf8(&delivery.payload)
                    .map_err(|_| rejected("original selected developer payload is not UTF-8"))?
                    .to_owned();
                serde_json::to_value(ContentItem::InputText { text })
                    .map_err(|_| rejected("original selected developer content cannot be encoded"))
            })
            .collect::<Result<_, AgentdPromptPipelineError>>()?;
        if expected.is_empty() {
            return Err(rejected(
                "original canonical Prompt selected no developer instructions",
            ));
        }
        let mut sequences = 0usize;
        let mut selected_items = 0usize;
        for item in input {
            if item.get("type").and_then(Value::as_str) != Some("message")
                || item.get("role").and_then(Value::as_str) != Some("developer")
            {
                continue;
            }
            let Some(content) = item.get("content").and_then(Value::as_array) else {
                continue;
            };
            sequences = sequences
                .checked_add(
                    content
                        .windows(expected.len())
                        .filter(|window| *window == expected.as_slice())
                        .count(),
                )
                .ok_or_else(|| rejected("canonical Prompt sequence count overflow"))?;
            selected_items = selected_items
                .checked_add(
                    content
                        .iter()
                        .filter(|item| expected.contains(item))
                        .count(),
                )
                .ok_or_else(|| rejected("canonical Prompt item count overflow"))?;
        }
        // One ordered sequence proves the original multiplicities. Counting
        // every exact selected ContentItem also rejects a partial duplicate in
        // this or another developer message. An indistinguishable host fragment
        // is ambiguous and cannot count as additional original-source evidence.
        if sequences != 1 || selected_items != expected.len() {
            return Err(rejected(
                "actual developer items omit, duplicate or change the prepared canonical Prompt",
            ));
        }
        Ok(())
    }

    /// Observe the original runtime writer's actual finalized-attempt record.
    /// Its provider_request_digest is the existing wire-semantic digest, not a
    /// full encoded-body digest. The caller separately proves the actual bytes.
    pub(crate) fn require_runtime_dispatch(
        &self,
        binding: &codex_extension_api::EphemeralModelInputFinalUseBinding,
    ) -> Result<(), AgentdPromptPipelineError> {
        self.require_provider(&binding.provider_id, &binding.model)?;
        let owner = self
            .source
            .owner
            .upgrade()
            .ok_or_else(|| rejected("original Prompt writer retired"))?;
        owner
            .runtime
            .ensure_available()
            .map_err(AgentdPromptPipelineError::Stage)?;
        let runtime = owner
            .runtime
            .state
            .try_lock()
            .map_err(|error| match error {
                TryLockError::Poisoned(_) => AgentdPromptPipelineError::StatePoisoned,
                TryLockError::WouldBlock => rejected("original Prompt runtime owner is busy"),
            })?;
        let key = PromptRuntimeKey {
            thread_id: binding.thread_id.clone(),
            turn_id: binding.turn_id.clone(),
        };
        let staged = runtime
            .staged
            .get(&key)
            .ok_or_else(|| rejected("original canonical Prompt stage is absent"))?;
        let dispatch = runtime
            .dispatch_records
            .get(&binding.attempt_id)
            .ok_or_else(|| {
                rejected("original Prompt runtime did not admit this physical attempt")
            })?;
        let checkpoint = runtime
            .canonical_runs
            .get(&key)
            .ok_or_else(|| rejected("original canonical dispatch has no durable run linkage"))?;
        let plan = self
            .source
            .memory_turn
            .as_deref()
            .ok_or_else(|| rejected("original canonical request plan is absent"))?;
        // Match the existing runtime's exclusive wall-clock deadline after
        // every asynchronous physical proof. A selected realization may shorten
        // this stage below the original canonical preparation's deadline.
        let observed_unix_ms = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .ok()
            .and_then(|elapsed| u64::try_from(elapsed.as_millis()).ok())
            .ok_or_else(|| rejected("original Prompt runtime clock unavailable"))?;
        let compiled = self.compiled();
        if !checkpoint.matches_original_binding(
            &plan.record,
            &plan.publication,
            self.source.bound.snapshot_digest,
            compiled.delivery_set_digest,
        ) || !dispatch_matches_attachment(dispatch, staged)
            || dispatch.thread_id != binding.thread_id
            || dispatch.turn_id != binding.turn_id
            || dispatch.attempt_id != binding.attempt_id
            || dispatch.request_binding_id != binding.request_binding_id
            || dispatch.provider_request_digest.to_string() != binding.wire_semantic_sha256.as_str()
            || staged.model != binding.model
            || staged.compilation_id != *compiled.compiled.receipt().compilation_id()
            || staged.context_attachment_digest != compiled.attachment.attachment_digest()
            || staged.context_payload_digest != compiled.attachment.payload_digest()
            || staged.deadline_ms > self.deadline_ms
            || observed_unix_ms >= staged.deadline_ms
            || dispatch.dispatched_unix_ms >= staged.deadline_ms
            || dispatch.dispatched_unix_ms > observed_unix_ms
            || staged.developer_fragments.len() != compiled.selected_deliveries.len()
            || staged
                .developer_fragments
                .iter()
                .zip(&compiled.selected_deliveries)
                .any(|(fragment, delivery)| {
                    fragment.text.as_bytes() != delivery.payload
                        || fragment.content_digest != delivery.binding.payload_digest
                })
            || runtime.terminal_records.contains_key(&binding.attempt_id)
        {
            return Err(rejected(
                "actual Prompt attempt differs from its retained canonical stage or is already terminal",
            ));
        }
        Ok(())
    }

    pub(crate) fn require_memory_turn_input(
        &self,
        record: &RunStartRecordV1,
        publication: &RunStartAppendReceipt,
        input: &AgentdObjectiveMemoryTurnInputV1,
    ) -> Result<(), AgentdPromptPipelineError> {
        let original = self.source.require_publication(record, publication)?;
        if &original.input != input {
            return Err(rejected(
                "post-admission text, retrieval query, limit or thread differs from the original plan",
            ));
        }
        self.revalidate()
    }

    pub(crate) fn memory_turn_input(
        &self,
    ) -> Result<&AgentdObjectiveMemoryTurnInputV1, AgentdPromptPipelineError> {
        self.source
            .memory_turn
            .as_deref()
            .map(|plan| &plan.input)
            .ok_or_else(|| rejected("canonical preparation retained no physical request plan"))
    }

    pub(crate) fn require_provider(
        &self,
        provider_id: &str,
        model: &str,
    ) -> Result<(), AgentdPromptPipelineError> {
        let plan = self
            .source
            .memory_turn
            .as_deref()
            .ok_or_else(|| rejected("canonical preparation retained no provider selection"))?;
        if plan.provider_id != provider_id || plan.model != model {
            return Err(rejected(
                "actual provider or model differs from the original canonical request plan",
            ));
        }
        self.revalidate()
    }

    pub(crate) fn model_profile(&self) -> &ContextModelProfileV2 {
        &self.source.bound.observation.compilation().model_profile
    }

    pub(crate) fn compiled(&self) -> &PromptRegistryCompiledContextV2 {
        self.source.bound.observation.compilation()
    }

    /// Stage only after Core has allocated its real thread/turn pair. The
    /// source's lifetime follows the original queue reservation. Its retirement
    /// asks the same runtime writer to clear only an already safe stage; any
    /// unresolved actual dispatch remains retained for original reconciliation.
    pub(crate) fn stage_memory_turn(
        &self,
        prepared: &PreparedAgentdIntelligenceRunV1,
        attached: &crate::RunReceipt,
        thread: &str,
        turn: &str,
        original_policy: Option<&crate::prompt_runtime::OriginalCanonicalPolicyAcknowledgement>,
    ) -> Result<Arc<dyn Send + Sync>, AgentdPromptPipelineError> {
        let plan = self
            .source
            .memory_turn
            .as_deref()
            .ok_or_else(|| rejected("canonical preparation retained no staged request plan"))?;
        if thread != plan.input.thread_id.to_string() {
            return Err(rejected("Core allocated another original request thread"));
        }
        self.revalidate()?;
        let owner = self
            .source
            .owner
            .upgrade()
            .ok_or_else(|| rejected("original Prompt owner retired"))?;
        let recovery = CanonicalRecoveryDraft::new(
            &plan.record,
            &plan.publication,
            prepared,
            attached,
            &plan.provider_id,
        )
        .map_err(AgentdPromptPipelineError::Stage)?
        .with_original_policy_receipt(original_policy);
        let disposition = self.source.stage_for_prepared_with_recovery(
            prepared,
            thread,
            turn,
            &plan.model,
            Some(recovery),
        )?;
        if disposition != PromptRuntimeStageDisposition::Inserted {
            return Err(rejected(
                "Core's new request must own a new original Prompt stage",
            ));
        }
        Ok(Arc::new(PromptStageLifetime {
            owner: Arc::downgrade(&owner.runtime),
            thread: thread.to_owned(),
            turn: turn.to_owned(),
        }))
    }
}

struct PromptStageLifetime {
    owner: Weak<AgentdPromptRuntimeOwner>,
    thread: String,
    turn: String,
}

impl Drop for PromptStageLifetime {
    fn drop(&mut self) {
        if let Some(owner) = self.owner.upgrade() {
            // Failure retains the original state. In particular an unresolved
            // dispatched attempt must never be retired by queue lifetime alone.
            if let Err(error) = owner.clear_turn(&self.thread, &self.turn) {
                tracing::debug!(thread_id = %self.thread, turn_id = %self.turn,
                    error = %error, "original Prompt stage retained at source retirement");
            }
        }
    }
}
