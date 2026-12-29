
use std::sync::Arc;
use codex_hepta_context_compiler::{ContextItem,ContextRole};
use codex_hepta_prompt_optimizer::{OptimizationRequest,PromptCandidate};
use codex_hepta_prompt_registry::{
    PromptRealizationBindingV2, PromptRoleV2, RealizationDeliveryV2,
};
use tokio::sync::oneshot;
use crate::{AgentdCanonicalObjectiveMaterialV1,AgentdError,AgentdSelectedTextOwnerV1};

// A UserInput::Text lane must never flatten a developer/system instruction
// or a tool schema. Source classification is supplied by the context owner.
fn verify_item(
    selected:&PromptCandidate, item:&ContextItem, binding:&PromptRealizationBindingV2, now_ms:u64,
) -> Result<(), &'static str> {
    binding.validate().map_err(|_| "invalid realization")?;
    if binding.role != PromptRoleV2::UserTemplate
        || binding.factor_id != selected.factor_id
        || binding.realization_id != selected.realization_id
        || binding.digest() != selected.support_digest
        || item.item_id != binding.realization_id
        || item.content_digest != binding.payload_digest
        || item.source_digest != binding.digest()
        || item.contains_secret || item.role != ContextRole::TrustedInstruction
        || item.token_count != u64::from(binding.token_cost)
        || binding.expires_unix_ms.is_some_and(|expiry| expiry<=now_ms)
    {
        return Err("registered user text differs from candidate or admitted context");
    }
    Ok(())
}

fn verify_delivery(
    selected:&PromptCandidate, item:&ContextItem, delivery:&RealizationDeliveryV2,
    expected_snapshot:Digest32, now_ms:u64,
) -> Result<(), &'static str> {
    delivery.validate().map_err(|_| "invalid payload delivery")?;
    if delivery.snapshot_digest != expected_snapshot || expected_snapshot.is_zero()
        || delivery.payload.len() > 32*1024 || std::str::from_utf8(&delivery.payload).is_err()
    {
        return Err("registered text snapshot, encoding or bound");
    }
    verify_item(selected,item,&delivery.binding,now_ms)
}

fn current_ms() -> Result<u64,&'static str> {
    crate::authbus_ingress::now_ms().map_err(|_| "prompt owner clock unavailable")
}

pub struct AgentdPromptGuardV1 {
    owner:Arc<AgentdPromptPipelineOwner>,
    set:EnumeratedPromptCandidatesV1,
    candidate:PromptCandidate,
    item:ContextItem,
}

impl AgentdPromptGuardV1 {
    fn read(&self) -> Result<RealizationDeliveryV2,&'static str> {
        let registry=self.owner.registry_for_read().map_err(|_| "prompt owner busy")?;
        let delivery=registry.dereference_realization_v2(
            &self.candidate.realization_id,
            &self.set.registry_snapshot,
            self.set.generation_vector_digest,
            &self.set.model_tuple,
            current_ms()?,
        ).map_err(|_| "prompt owner rejected current realization")?;
        verify_delivery(&self.candidate,&self.item,&delivery,self.set.registry_snapshot.snapshot_digest,current_ms()?)?;
        Ok(delivery)
    }

    pub fn require_current(&self, model:&str) -> Result<(),AgentdError> {
        if self.set.model_tuple.model_id.as_str()!=model {
            return Err(AgentdError::Invalid("actual model differs from selected tuple".into()));
        }
        self.refresh()
    }

    pub(crate) fn refresh(&self) -> Result<(),AgentdError> {
        self.read().map(|_| ()).map_err(|e| AgentdError::Invalid(e.into()))
    }
}

struct RegistryText {
    owner:Arc<AgentdPromptPipelineOwner>,
    set:EnumeratedPromptCandidatesV1,
    items:Vec<ContextItem>,
    guard:oneshot::Sender<AgentdPromptGuardV1>,
}

impl AgentdSelectedTextOwnerV1 for RegistryText {
    fn resolve(self:Box<Self>, selected:&PromptCandidate, remaining_micros:u64)
        -> Result<(ContextItem,String), &'static str> {
        if remaining_micros==0 {
            return Err("selection expired");
        }
        let RegistryText { owner,set,items,guard }=*self;
        let item=items.into_iter().find(|v| v.item_id==selected.realization_id)
            .ok_or("missing classified realization")?;
        let token=AgentdPromptGuardV1 { owner,set,candidate:selected.clone(),item:item.clone() };
        let text=String::from_utf8(token.read()?.payload).map_err(|_| "selected payload encoding")?;
        guard.send(token).map_err(|_| "selection dropped")?;
        Ok((item,text))
    }
}

pub(crate) fn bind_registry_text(
    material:&AgentdCanonicalObjectiveMaterialV1<'_>,
    prompts:&OptimizationRequest,
    enumeration:PromptEnumerationRequestV1,
    items:Vec<ContextItem>,
) -> Result<(Box<dyn AgentdSelectedTextOwnerV1>,oneshot::Receiver<AgentdPromptGuardV1>),AgentdError> {
    let invalid=||AgentdError::Invalid("registered realizations differ from owner input".into());
    let observed=material.current_prompt_registry().map_err(|_| invalid())?;
    let set=material.enumerate_prompt_candidates(&observed,enumeration).map_err(|_| invalid())?;
    if set.omitted_count!=0 || set.receipt.authority.grants_any()
        || set.receipt.objective_digest!=prompts.objective_digest
        || set.receipt.registry_digest!=prompts.registry_snapshot_digest
        || set.candidates.len()!=prompts.candidates.len() || items.len()!=set.candidates.len()
    {
        return Err(invalid());
    }
    let mut seen=std::collections::BTreeSet::new();
    for candidate in &prompts.candidates {
        let realized=set.candidates.iter().find(|v| v.factor_id==candidate.factor_id)
            .ok_or_else(invalid)?;
        let item=items.iter().find(|v| v.item_id==candidate.realization_id).ok_or_else(invalid)?;
        if !seen.insert(candidate.factor_id.clone())
            || candidate.registry_digest!=observed.snapshot_digest
            || realized.binding_digest!=candidate.support_digest
        {
            return Err(invalid());
        }
        verify_item(candidate,item,&realized.realization,current_ms().map_err(|_| invalid())?)
            .map_err(|_| invalid())?;
    }
    let (guard,rx)=oneshot::channel();
    let resolver=RegistryText { owner:material.prompt(), set, items, guard };
    Ok((Box::new(resolver),rx))
}
