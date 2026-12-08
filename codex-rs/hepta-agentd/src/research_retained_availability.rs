//! Borrow the real independently held A owner; no decoder reconstructs it.
use super::*;

pub(crate) struct RetainedToolAvailabilityEntryV1<'a> {
    owner:&'a ResearchRetainedToolHistoryV1,namespace:&'a ResearchLearningNamespaceV1,
    memory:&'a ResearchToolStateMemoryV1,pin:&'a RetainedReplayPinV1,
}
impl ResearchRetainedToolHistoryV1 {
    pub(crate) async fn available_entry<'a>(&'a self,namespace:&'a ResearchLearningNamespaceV1,memory:&'a ResearchToolStateMemoryV1)
        -> Result<RetainedToolAvailabilityEntryV1<'a>> {
        self.check_control(namespace,memory).await?;
        Ok(RetainedToolAvailabilityEntryV1 {owner:self,namespace,memory,pin:self.historical_pin()?})
    }
}
impl RetainedToolAvailabilityEntryV1<'_> {
    pub(crate) fn require_host(&self,host:&HostCurrentCutMemoryV1) -> std::result::Result<(),HostError> {
        if !std::ptr::eq(self.memory.memory.as_ref(),host) {return Err(HostError::Invalid("retention requires its exact live Host owner"));}Ok(())
    }
    /// The caller already holds that Host mutex. Reenter only independent A,
    /// namespace and Registry control here, before the final dispatch fence.
    pub(crate) fn check_without_host(&self) -> Result<()> {
        self.owner.check_control_files(self.namespace,self.memory)?;
        self.owner.check_control_permission(self.namespace,self.memory)
    }
    pub(crate) fn plan(&self) -> &RetainedReplayPlanV1 {&self.owner.identity.plan}
    pub(crate) fn pin(&self) -> &RetainedReplayPinV1 {self.pin}
    pub(crate) fn retention_lease(&self) -> &AuthorityLease {&self.owner.identity.retention_lease}
    pub(crate) fn identity_sha256(&self) -> &Sha256Digest {&self.owner.observed.identity_sha256}
    pub(crate) fn floor_sha256(&self) -> Result<Sha256Digest> {Ok(digest(&serde_json::to_vec(&self.owner.observed)?))}
    pub(crate) fn recheck_time(&self,now:u64) -> std::result::Result<(),HostError> {
        let lease=self.retention_lease();
        if now<self.namespace.identity.issued_at_unix_ms || now>=self.namespace.identity.expires_at_unix_ms
            || now<lease.issued_at_unix_ms || now>=lease.expires_at_unix_ms {
            return Err(HostError::Invalid("original retained namespace/A time window ended"));
        }Ok(())
    }
}
