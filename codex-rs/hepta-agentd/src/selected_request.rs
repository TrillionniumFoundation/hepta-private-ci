//! One-item native profile. Never flatten untrusted evidence into user text.
use codex_hepta_context_compiler::{CompilationRequest, ContextItem, ContextRole, compile};
use codex_hepta_prompt_optimizer::{OptimizationRequest, PromptCandidate, optimize};
use codex_hepta_types::{Digest32, StableId};

/// A live owner must resolve the selected realization from the pinned registry.
/// Implementations must enforce their own authorization, freshness and deadline.
pub trait AgentdSelectedTextOwnerV1: Send {
    fn resolve(
        self: Box<Self>,
        selected: &PromptCandidate,
        remaining_micros: u64,
    ) -> Result<(ContextItem, String), &'static str>;
}

// Deliberately no Debug, Clone, Deserialize or public constructor.
pub(crate) struct SelectedText {
    candidate: StableId,
    objective: Digest32,
    snapshot: Digest32,
    portfolio: Digest32,
    context: Digest32,
    bytes: String,
}

impl SelectedText {
    pub(crate) fn context(&self) -> Digest32 {
        self.context
    }

    pub(crate) fn open(
        self,
        candidate: &StableId,
        objective: Digest32,
        snapshot: Digest32,
        portfolio: Digest32,
        context: Digest32,
    ) -> Result<String, &'static str> {
        if self.candidate != *candidate
            || self.objective != objective
            || self.snapshot != snapshot
            || self.portfolio != portfolio
            || self.context != context
        {
            return Err("selected material differs from admitted run");
        }
        Ok(self.bytes)
    }
}

pub(crate) struct SelectedInput {
    pub(crate) registry: Digest32,
    pub(crate) portfolio: Digest32,
    pub(crate) prompts: OptimizationRequest,
    pub(crate) context: CompilationRequest,
}

impl SelectedInput {
    pub(crate) fn compile(
        self,
        candidate: &StableId,
        remaining_micros: u64,
        owner: Box<dyn AgentdSelectedTextOwnerV1>,
    ) -> Result<SelectedText, &'static str> {
        let started = std::time::Instant::now();
        let budget = std::time::Duration::from_micros(remaining_micros);
        let mut context = self.context;
        if self.registry.is_zero()
            || self.prompts.registry_snapshot_digest != self.registry
            || self.prompts.objective_digest != context.objective_digest
            || !context.items.is_empty()
        {
            return Err("invalid selected context template");
        }
        // Replay the actual deterministic V1 optimizer. An admissible ID in
        // the request alone does not imply that the portfolio selected it.
        let receipt = optimize(self.prompts.clone()).map_err(|_| "portfolio replay")?;
        if receipt.authority.grants_any()
            || receipt.receipt_digest != self.portfolio
            || !receipt.selected.contains(candidate)
        {
            return Err("candidate outside actual portfolio");
        }
        let selected = self.prompts.candidates.iter()
            .find(|v| &v.candidate_id == candidate).ok_or("selection missing")?;
        let remaining = budget.checked_sub(started.elapsed())
            .and_then(|t| u64::try_from(t.as_micros()).ok())
            .filter(|t| *t > 0).ok_or("selection expired")?;
        let (item, bytes) = owner.resolve(selected, remaining)?;
        if bytes.is_empty()
            || bytes.len() > 32 * 1024
            || item.role != ContextRole::TrustedInstruction
            || item.item_id != selected.realization_id
            || item.source_digest != selected.support_digest
            || item.content_digest != Digest32::of_bytes(bytes.as_bytes())
        {
            return Err("text does not realize the selected item");
        }
        let objective = context.objective_digest;
        let snapshot = context.run_snapshot_digest;
        context.items.push(item);
        let compiled = compile(context).map_err(|_| "selected context compilation")?;
        if compiled.authority.grants_any()
            || compiled.trusted_instruction_ids.as_slice() != std::slice::from_ref(&selected.realization_id)
            || !compiled.untrusted_evidence_ids.is_empty()
            || !compiled.omitted_ids.is_empty()
            || compiled.context_digest.is_zero()
            || started.elapsed() >= budget
        {
            return Err("incomplete or late selected context");
        }
        Ok(SelectedText {
            candidate: candidate.clone(), objective, snapshot,
            portfolio: receipt.receipt_digest, context: compiled.context_digest, bytes,
        })
    }
}
