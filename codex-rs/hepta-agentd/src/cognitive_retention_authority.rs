//! A separately issued exact-retention permission; old owner operations stay fixed.
use super::*;
use super::super::retained_replay::RetainedReplayPlanV1;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
#[path="cognitive_retained_use_authority.rs"]
mod retained_use;
pub(super) use retained_use::RegistryRetainedUseAuthorityV1;

pub(crate) struct RegistryRetentionAuthorityV1 {
    original_owner:AuthorityLease,
    actual:AuthorityLease,
    binding:AuthorityLeaseBinding,
}
impl RegistryMemoryAuthorityV1 {
    pub(crate) fn retention_owner_lease_sha256(&self) -> Result<Sha256Digest> {
        hash(&("hepta.host.retention.original-owner-lease.v1",&self.actual_lease))
    }
    pub(crate) fn retention_binding_v1(&self,plan:&RetainedReplayPlanV1) -> Result<AuthorityLeaseBinding> {
        let until=u64::try_from(plan.retain_until_unix_seconds).map_err(|_|E::Invalid("retention expiry"))?
            .checked_mul(1000).ok_or(E::Invalid("retention expiry overflow"))?;
        let owner_end=self.material.lease_expires_at_unix_seconds.checked_mul(1000).ok_or(E::Invalid("owner expiry overflow"))?;
        if plan.schema!="hepta.host.retained-replay-plan.v1" || plan.owner_id!=self.material.agent_id
            || plan.owner_binding_sha256!=self.binding_digest()? || plan.original_cut.owner_agent_id!=self.material.agent_id
            || plan.owner_lease_sha256!=self.retention_owner_lease_sha256()?
            || plan.sources.is_empty() || plan.sources.len()>16 || plan.prepared_at_unix_ms==0
            || until<=plan.prepared_at_unix_ms || until>owner_end
            || plan.operation_key.is_empty() || plan.operation_key.len()>128
            || !plan.operation_key.bytes().all(|b|b.is_ascii_alphanumeric() || b"_-.:".contains(&b)) {
            return Err(E::Invalid("retention explicit scope/owner/window"));
        }
        let scope=serde_json::to_vec(&("hepta.host.retention-owner.scope.v1",&self.binding,&self.root,&self.scope))?;
        let payload=serde_json::to_vec(&("hepta.host.retention-owner.operations.v1",
            ["retain-exact-current-replay-history","inspect-retained-history","require-separate-short-use-before-consumption"],
            "old rows and expiry remain historical; every original withdrawal dependency remains binding; no cross-owner/root continuation",plan))?;
        Ok(AuthorityLeaseBinding {principal_id:self.scope.principal_id.clone(),operation_class:"hepta.memory.retention-owner.v1".into(),
            destination_id:"hepta.memory.retained-private-history.v1".into(),scope_sha256:sha2::Sha256::digest(scope).into(),
            payload_sha256:sha2::Sha256::digest(payload).into()})
    }
    pub(crate) fn retention_authority_v1(&self,plan:&RetainedReplayPlanV1,lease_id:&str,revision:u64)
        -> Result<RegistryRetentionAuthorityV1> {
        self.check_current()?;
        let binding=self.retention_binding_v1(plan)?;
        let token=self.registry.verify_use(lease_id,revision,&binding).map_err(|e|E::Authority(e.to_string()))?;
        let actual=token.lease().clone();
        let until=u64::try_from(plan.retain_until_unix_seconds).map_err(|_|E::Invalid("retention expiry"))?
            .checked_mul(1000).ok_or(E::Invalid("retention expiry overflow"))?;
        if actual.lease_id==self.actual_lease.lease_id || actual.issued_at_unix_ms<plan.prepared_at_unix_ms
            || actual.expires_at_unix_ms<until || actual.expires_at_unix_ms>self.actual_lease.expires_at_unix_ms {
            return Err(E::Invalid("retention grant must explicitly cover the original bounded plan"));
        }
        self.registry.with_verified_use(token,&binding,||()).map_err(|e|E::Authority(e.to_string()))?;
        Ok(RegistryRetentionAuthorityV1 {original_owner:self.actual_lease.clone(),actual,binding})
    }
}
impl RegistryRetentionAuthorityV1 {
    pub(crate) fn dispatch<T>(&self,owner:&RegistryMemoryAuthorityV1,entry:impl FnOnce(&[VerifiedUseTokenWitnessV1;2])->Result<T>)
        -> Result<(Result<T>,[VerifiedUseTokenWitnessV1;2])> {
        if owner.actual_lease!=self.original_owner {return Err(E::Invalid("retention original owner grant changed"));}
        let original=owner.current_token()?;
        let retained=owner.registry.verify_use(&self.actual.lease_id,self.actual.revision,&self.binding).map_err(|e|E::Authority(e.to_string()))?;
        if retained.lease()!=&self.actual {return Err(E::Invalid("retention original explicit grant changed"));}
        owner.registry.with_dispatch_pair_v1([original,retained],[&owner.binding,&self.binding],entry).map_err(|e|E::Authority(e.to_string()))
    }
    pub(crate) fn record(&self,plan:&RetainedReplayPlanV1,witnesses:&[VerifiedUseTokenWitnessV1;2]) -> Result<Vec<u8>> {
        Ok(serde_json::to_vec(&serde_json::json!({"schema":"hepta.host.retention-admission.v1","plan":plan,
            "original_owner_lease":self.original_owner,"retention_lease":self.actual,"admission_witnesses":witnesses,
            "witnesses_are_current_authority":false,"cross_owner_or_root_continuation":"HOLD"}))?)
    }
}
