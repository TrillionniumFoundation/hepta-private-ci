//! Explicit short U; neither H/A nor the original seven operations imply it.
use super::*;
use super::super::super::retained_use::RetainedReplayUsePlanV1;
use crate::research_learning_namespace::RetainedToolAvailabilityEntryV1;

pub(crate) struct RegistryRetainedUseAuthorityV1 {
    retention:RegistryRetentionAuthorityV1,actual:AuthorityLease,binding:AuthorityLeaseBinding,
}
impl RegistryMemoryAuthorityV1 {
    pub(crate) fn retained_use_binding_v1(&self,a:&RetainedToolAvailabilityEntryV1<'_>,plan:&RetainedReplayUsePlanV1) -> Result<AuthorityLeaseBinding> {
        let retained=self.retention_binding_v1(a.plan())?;
        let a_end=u64::try_from(a.plan().retain_until_unix_seconds).map_err(|_|E::Invalid("A expiry"))?.checked_mul(1000).ok_or(E::Invalid("A expiry overflow"))?;
        if plan.schema!="hepta.host.retained-source-use-plan.v1" || plan.request_key.is_empty() || plan.request_key.len()>80
            || !plan.request_key.bytes().all(|b|b.is_ascii_alphanumeric() || b"_-".contains(&b))
            || plan.retention_plan_sha256!=hash(a.plan())? || plan.availability_pin!=*a.pin()
            || plan.availability_identity_sha256!=*a.identity_sha256()
            || plan.availability_floor_sha256!=a.floor_sha256().map_err(|e|E::Authority(e.to_string()))?
            || plan.retention_lease_sha256!=hash(a.retention_lease())?
            || !(1..=30_000).contains(&plan.expires_at_unix_ms.saturating_sub(plan.prepared_at_unix_ms))
            || plan.expires_at_unix_ms>a_end || plan.expires_at_unix_ms>self.actual_lease.expires_at_unix_ms
            || !(1..=16*1024*1024).contains(&plan.maximum_content_bytes) || !(1..=30_000_000).contains(&plan.maximum_elapsed_micros) {
            return Err(E::Invalid("exact retained U identity/bounds"));
        }
        Ok(AuthorityLeaseBinding {principal_id:self.scope.principal_id.clone(),operation_class:"hepta.memory.retained-source-use.v1".into(),
            destination_id:"hepta.memory.retained-private-bodies.v1".into(),
            scope_sha256:sha2::Sha256::digest(serde_json::to_vec(&("hepta.host.retained-use.scope.v1",&self.binding,&retained,&self.scope))?).into(),
            payload_sha256:sha2::Sha256::digest(serde_json::to_vec(&("hepta.host.retained-use.operations.v1",
                "bounded original Memory bodies and citation commitments only; no ModelUpdate/ACT/GoalError/adoption",plan))?).into()})
    }
    pub(crate) fn retained_use_authority_v1(&self,a:&RetainedToolAvailabilityEntryV1<'_>,plan:&RetainedReplayUsePlanV1,
        lease_id:&str,revision:u64) -> Result<RegistryRetainedUseAuthorityV1> {
        let retained=a.retention_lease();let retention=self.retention_authority_v1(a.plan(),&retained.lease_id,retained.revision)?;
        if retention.actual!=*retained {return Err(E::Invalid("original retention grant differs"));}
        let binding=self.retained_use_binding_v1(a,plan)?;
        let token=self.registry.verify_use(lease_id,revision,&binding).map_err(|e|E::Authority(e.to_string()))?;
        let actual=token.lease().clone();
        if actual.issued_at_unix_ms<plan.prepared_at_unix_ms || actual.expires_at_unix_ms!=plan.expires_at_unix_ms {
            return Err(E::Invalid("short U grant does not match the frozen plan window"));
        }
        Ok(RegistryRetainedUseAuthorityV1 {retention,actual,binding})
    }
}
impl RegistryRetainedUseAuthorityV1 {
    pub(crate) fn dispatch<T>(&self,owner:&RegistryMemoryAuthorityV1,consume:impl FnOnce(&[VerifiedUseTokenWitnessV1;3])->Result<T>)
        -> Result<(Result<T>,[VerifiedUseTokenWitnessV1;3])> {
        if owner.actual_lease!=self.retention.original_owner {return Err(E::Invalid("retained U original Memory owner changed"));}
        let first=owner.current_token()?;
        let second=owner.registry.verify_use(&self.retention.actual.lease_id,self.retention.actual.revision,&self.retention.binding).map_err(|e|E::Authority(e.to_string()))?;
        let third=owner.registry.verify_use(&self.actual.lease_id,self.actual.revision,&self.binding).map_err(|e|E::Authority(e.to_string()))?;
        if second.lease()!=&self.retention.actual || third.lease()!=&self.actual {return Err(E::Invalid("retained U exact grant changed"));}
        owner.registry.with_dispatch_triple_v1([first,second,third],[&owner.binding,&self.retention.binding,&self.binding],consume).map_err(|e|E::Authority(e.to_string()))
    }
    pub(crate) fn recheck_time(&self,now:u64) -> Result<()> {
        for lease in [&self.retention.original_owner,&self.retention.actual,&self.actual] {
            if now<lease.issued_at_unix_ms || now>=lease.expires_at_unix_ms {return Err(E::Invalid("retained U original permission time ended"));}
        }Ok(())
    }
}
