//! Read the original Prompt owner without granting selection or final-use rights.

use std::sync::MutexGuard;
use std::sync::TryLockError;

use codex_hepta_prompt_optimizer::canonical::CanonicalPromptError;
use codex_hepta_prompt_optimizer::canonical::MAX_CANONICAL_PROMPT_FACTORS;
use codex_hepta_prompt_registry::PromptRegistry;
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;

use super::AgentdPromptPipelineError;
use super::AgentdPromptPipelineOwner;
use super::DurablePromptRegistry;
use super::EnumeratedPromptCandidatesV1;
use super::PromptEnumerationRequestV1;
use super::enumerate_factors_v1;

/// A historical observation of this owner's exact registry image. It grants no
/// currentness lease; enumeration and final use must revalidate their inputs.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct PromptRegistryCurrentV1 {
    pub revision: Revision,
    pub lifecycle_frontier: u64,
    pub revocation_frontier: u64,
    pub snapshot_digest: Digest32,
}

impl PromptRegistryCurrentV1 {
    fn observe(registry: &PromptRegistry) -> Self {
        Self {
            revision: registry.revision(),
            lifecycle_frontier: registry.lifecycle_frontier(),
            revocation_frontier: registry.revocation_frontier(),
            snapshot_digest: registry.snapshot_digest(),
        }
    }
}

impl AgentdPromptPipelineOwner {
    fn registry_for_read(
        &self,
    ) -> Result<MutexGuard<'_, DurablePromptRegistry>, AgentdPromptPipelineError> {
        match self.registry.try_lock() {
            Ok(registry) => Ok(registry),
            Err(TryLockError::WouldBlock) => Err(AgentdPromptPipelineError::CandidateSource(
                "prompt registry owner is busy".to_string(),
            )),
            Err(TryLockError::Poisoned(_)) => Err(AgentdPromptPipelineError::StatePoisoned),
        }
    }

    /// Read this live owner, without reopening its directory or waiting on a
    /// mutation. Busy, poisoned and unreconciled owners remain unavailable.
    pub fn current_registry(&self) -> Result<PromptRegistryCurrentV1, AgentdPromptPipelineError> {
        let owner = self.registry_for_read()?;
        let registry = owner
            .registry()
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
        Ok(PromptRegistryCurrentV1::observe(registry))
    }

    pub(crate) fn enumerate_current_candidates(
        &self,
        objective_digest: Digest32,
        expected: &PromptRegistryCurrentV1,
        mut request: PromptEnumerationRequestV1,
    ) -> Result<EnumeratedPromptCandidatesV1, AgentdPromptPipelineError> {
        let owner = self.registry_for_read()?;
        let registry = owner
            .registry()
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
        if request.objective_digest != objective_digest {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt enumeration objective differs from the admitted objective".to_string(),
            ));
        }
        if PromptRegistryCurrentV1::observe(registry) != *expected {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt registry changed since the expected observation".to_string(),
            ));
        }
        if request.required_factor_ids.len() > MAX_CANONICAL_PROMPT_FACTORS {
            return Err(AgentdPromptPipelineError::CandidateSource(
                CanonicalPromptError::CandidateLimit.to_string(),
            ));
        }
        if request.now_unix_ms == 0 {
            return Err(AgentdPromptPipelineError::CandidateSource(
                CanonicalPromptError::InvalidTime.to_string(),
            ));
        }
        // A caller may request a stricter future cutoff, but cannot revive an
        // expired realization by backdating this current-owner read.
        let now = crate::authbus_ingress::now_ms()
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
        request.now_unix_ms = request.now_unix_ms.max(now);
        let candidates = enumerate_factors_v1(registry, request)
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
        if candidates.candidates.is_empty() {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt registry has no compatible candidates".to_string(),
            ));
        }
        Ok(candidates)
    }
}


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
    verify_token_price(selected,binding)?;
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

// Optional only for deployments defining the V1 portfolio price as tokens.
// Never infer how a signed monetary or composite cost is to be converted.
fn verify_token_price(
    selected:&PromptCandidate, binding:&PromptRealizationBindingV2,
) -> Result<(), &'static str> {
    if selected.cost==0 || selected.cost!=u64::from(binding.token_cost) {
        return Err("V1 cost differs from registered token units");
    }
    Ok(())
}

#[cfg(test)]
mod int02_ordinary_091_registration {
    // Digest/role conformance only. Nothing here is an enrollment or signed grant.
    use super::*;
    use codex_hepta_types::{AuthorityPosture,FixedQ32,StableId};
    fn hash(v:&str)->Digest32{Digest32::of_bytes(v.as_bytes())}
    fn id(v:&str)->StableId{StableId::new(v).unwrap()}

    fn example(role:PromptRoleV2)->(PromptCandidate,ContextItem,RealizationDeliveryV2) {
        let binding=PromptRealizationBindingV2 {
            realization_id:id("realization"),factor_id:id("factor"),model_id:id("model"),
            model_version:"v1".to_string(),model_digest:hash("model"),
            tokenizer_digest:hash("tokenizer"),template_digest:hash("template"),
            tool_schema_digest:hash("tools"),context_profile_digest:hash("context"),
            locale_id:id("en"),role,payload_digest:hash("one"),token_cost:5,expires_unix_ms:Some(21),
        };
        let item=ContextItem {
            item_id:binding.realization_id.clone(),role:ContextRole::TrustedInstruction,
            content_digest:binding.payload_digest,source_digest:binding.digest(),token_count:5,contains_secret:false,
        };
        let selected=PromptCandidate{
            candidate_id:id("candidate"),factor_id:binding.factor_id.clone(),
            realization_id:binding.realization_id.clone(),registry_digest:hash("registry"),
            admitted:true,legal:true,expected_gain:FixedQ32::ONE,cost:5,support_digest:binding.digest(),
        };
        let mut delivery=RealizationDeliveryV2 {
            binding,snapshot_digest:hash("snapshot"),payload:b"one".to_vec(),
            delivery_digest:Digest32::ZERO,authority:AuthorityPosture::DENY_ALL,
        };
        delivery.delivery_digest=delivery.compute_digest();
        delivery.validate().unwrap();
        (selected,item,delivery)
    }

    #[test]
    fn role_is_enforced_even_for_internally_consistent_deliveries(){
        for role in [PromptRoleV2::DeveloperInstruction,PromptRoleV2::SystemInstruction,PromptRoleV2::ToolSchemaFragment]{
            let (c,i,d)=example(role);
            assert!(verify_delivery(&c,&i,&d,hash("snapshot"),20).is_err());
        }
        let (c,i,d)=example(PromptRoleV2::UserTemplate);
        assert!(verify_delivery(&c,&i,&d,hash("snapshot"),20).is_ok());
        assert!(verify_delivery(&c,&i,&d,hash("snapshot"),21).is_err());
    }

    #[test]
    fn owner_digest_and_realization_must_both_match(){
        let (c,mut i,mut d)=example(PromptRoleV2::UserTemplate);
        d.payload=b"two".to_vec();
        d.binding.payload_digest=hash("two");
        i.content_digest=hash("two");
        i.source_digest=d.binding.digest();
        d.delivery_digest=d.compute_digest();
        d.validate().unwrap();
        assert!(verify_delivery(&c,&i,&d,hash("snapshot"),20).is_err());
    }

    #[test]
    fn cross_snapshot_or_different_content_fails(){
        for case in 0..12 {
            let (mut c,mut i,mut d)=example(PromptRoleV2::UserTemplate);
            match case {
                0=>c.factor_id=id("other"),
                1=>c.realization_id=id("other"),
                2=>i.token_count+=1,
                3=>i.contains_secret=true,
                4=>i.role=ContextRole::UntrustedEvidence,
                5=>i.source_digest=hash("other"),
                6=>i.content_digest=hash("other"),
                7=>i.item_id=id("other"),
                8=>d.payload[0]=b'x',
                9=>d.delivery_digest=hash("other"),
                10=>{d.snapshot_digest=hash("other");d.delivery_digest=d.compute_digest();},
                _=>{d.binding.model_digest=hash("other");d.delivery_digest=d.compute_digest();},
            }
            assert!(verify_delivery(&c,&i,&d,hash("snapshot"),20).is_err(),"case {case}");
        }
    }

    // Additional policy choice for hosts pricing V1 exclusively in model tokens.
    // No grants, no secret inputs and no evidence about any deployed owner.
    #[test]
    fn same_support_and_delivery_different_v1_budget_effect(){
        use codex_hepta_prompt_optimizer::{OptimizationRequest,optimize};
        let (c,i,d)=example(PromptRoleV2::UserTemplate);
        let run=|p:PromptCandidate,budget| optimize(OptimizationRequest{
            decision_id:id("choice"),
            objective_digest:hash("objective"),
            registry_snapshot_digest:p.registry_digest,
            budget,maximum_selected:1,candidates:vec![p],
        }).unwrap();
        let mut q=c.clone();
        q.cost=1;
        // Unmodified revision C validates selected item and model delivery,
        // but V1 price units are not linked to the registration token count.
        assert_eq!(q.support_digest,c.support_digest);
        assert!(verify_delivery(&c,&i,&d,hash("snapshot"),20).is_ok());
        assert!(verify_delivery(&q,&i,&d,hash("snapshot"),20).is_err());
        let expensive=run(c.clone(),1);
        let cheap=run(q.clone(),1);
        assert!(expensive.selected.is_empty());
        assert_eq!(cheap.selected,vec![q.candidate_id.clone()]);
        assert_ne!(expensive.receipt_digest,cheap.receipt_digest);
        assert_eq!(run(c.clone(),5).selected,vec![q.candidate_id.clone()]);
        assert!(verify_token_price(&q,&d.binding).is_err());
        assert!(verify_token_price(&c,&d.binding).is_ok());
    }
    #[test]
    fn token_price_scope_preserves_exact_binding_cost(){
        let (mut c,_,mut d)=example(PromptRoleV2::UserTemplate);
        for n in [1_u32,5,250,1000000,u32::MAX] {
            d.binding.token_cost=n;
            for cost in [0,1,4,5,6,250,1000000,u64::from(u32::MAX),u64::MAX] {
                c.cost=cost;
                assert_eq!(verify_token_price(&c,&d.binding).is_ok(),cost==u64::from(n));
            }
        }
    }

}
