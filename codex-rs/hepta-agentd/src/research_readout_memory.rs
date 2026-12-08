//! Actual new Memory/registry/current-cut owners under an explicitly enrolled
//! research namespace. No fixture identity, synthetic clock or self-attested
//! descriptor substitutes for the independent retained authority stores.
use super::*;
use crate::authored_tool_state_root::AuthoredToolStateRootV1;
use crate::{AuthoredGoalErrorRootV1,HostCurrentCutMemoryV1,HostMemoryRecoveryScopeV1,MemoryCurrentCutFrontierV1,RegistryMemoryAuthorityV1,host_memory_recovery_binding_v1};
use codex_hepta_contracts::{AgentId,Sha256Digest};
use codex_hepta_contracts::authority_lease::{AuthorityLease,AuthorityLeaseFrontier,AuthorityLeaseRegistry};
use codex_hepta_memory::{CognitiveAccess,FederationConsumerAccess};
use codex_hepta_paths::HeptaFleetRoot;
use std::io::Read;

const DIRECTORY: &str = "authored-readout-memory";
#[path="research_memory_profile.rs"]
mod profile;
use profile::{MemoryIdentity,Profile};
#[path="research_tool_state_source_read.rs"]
mod tool_source_read;
pub(crate) use tool_source_read::ToolStateOriginalSourceReadV1;

#[path="research_retained_tool_history.rs"]
mod retained_tool_history;
pub(crate) use retained_tool_history::{CapturedRetainedToolPreparationV1,ResearchRetainedToolHistoryV1,RetainedToolAvailabilityEntryV1};

pub(crate) struct ResearchMemoryOwnerV1 {
    pub(crate) memory:Arc<HostCurrentCutMemoryV1>,
    pub(crate) admin:Arc<AuthorityLeaseRegistry>,
    pub(crate) access:CognitiveAccess,
    pub(crate) consumer:FederationConsumerAccess,
    identity:MemoryIdentity,
    _identity_floor:FileAuthorityFrontierStoreV1<MemoryIdentity>,
    _data:File,_custody:File,
}
impl ResearchMemoryOwnerV1 {
    pub(super) fn namespace_pin(&self) -> &ResearchLearningNamespacePinV1 { self.identity.view().namespace_pin }
    pub(crate) fn parameter_scope(&self) -> &str { &self.identity.view().scope.replay_parameter_scope }
    async fn close(self) -> Result<()> {
        Arc::try_unwrap(self.memory).map_err(|_|"a live consumer still holds the original Memory owner")?.close().await;
        Ok(())
    }
}
pub(crate) struct ResearchReadoutMemoryV1(ResearchMemoryOwnerV1);
pub(crate) struct ResearchToolStateMemoryV1(ResearchMemoryOwnerV1);
impl std::ops::Deref for ResearchReadoutMemoryV1 {
    type Target=ResearchMemoryOwnerV1;
    fn deref(&self) -> &Self::Target { &self.0 }
}
impl std::ops::Deref for ResearchToolStateMemoryV1 {
    type Target=ResearchMemoryOwnerV1;
    fn deref(&self) -> &Self::Target { &self.0 }
}
impl ResearchReadoutMemoryV1 {
    /// A point observation for planning a new bounded session. The original
    /// owner lease is not changed; every later use still checks real authority.
    pub(crate) async fn original_source_authority_expiry(&self) -> Result<u64> {
        self.memory.current_anchor().await?;
        let view=self.0.identity.view();
        let original=self.admin.read_lease(view.lease_id)?.ok_or("original source authority lease absent")?;
        if original.lease.revision!=view.lease_revision {return Err("original source authority revision changed".into());}
        self.memory.current_anchor().await?;Ok(original.lease.expires_at_unix_ms)
    }
    pub(crate) async fn close(self) -> Result<()> { self.0.close().await }
}
impl ResearchToolStateMemoryV1 { pub(crate) async fn close(self) -> Result<()> { self.0.close().await } }

impl ResearchLearningNamespaceV1 {
    pub(crate) async fn create_readout_memory(&self,root:&AuthoredGoalErrorRootV1,lifetime_ms:u64) -> Result<ResearchReadoutMemoryV1> {
        Ok(ResearchReadoutMemoryV1(self.create_profile_memory(Profile::Readout(root),lifetime_ms).await?))
    }
    pub(crate) async fn open_readout_memory(&self,root:&AuthoredGoalErrorRootV1) -> Result<ResearchReadoutMemoryV1> {
        Ok(ResearchReadoutMemoryV1(self.open_profile_memory(Profile::Readout(root)).await?))
    }
    pub(crate) async fn create_tool_state_memory(&self,root:&AuthoredToolStateRootV1,lifetime_ms:u64) -> Result<ResearchToolStateMemoryV1> {
        Ok(ResearchToolStateMemoryV1(self.create_profile_memory(Profile::ToolState(root),lifetime_ms).await?))
    }
    pub(crate) async fn open_tool_state_memory(&self,root:&AuthoredToolStateRootV1) -> Result<ResearchToolStateMemoryV1> {
        Ok(ResearchToolStateMemoryV1(self.open_profile_memory(Profile::ToolState(root)).await?))
    }
    async fn create_profile_memory(&self,root:Profile<'_>,lifetime_ms:u64) -> Result<ResearchMemoryOwnerV1> {
        self.check_current()?;root.check_namespace(self)?;let names=root.names();
        let now=self.clock.now_unix_ms()?;
        let expires=now.checked_add(lifetime_ms).ok_or("Memory expiry overflow")?;
        if !(30_000..=3_600_000).contains(&lifetime_ms) || expires>self.identity.expires_at_unix_ms {
            return Err("explicit bounded Memory lifetime must remain within original research enrollment".into());
        }
        let data=files::create_directory(&self._data,names.directory)?;
        let custody=files::create_directory(&self._custody,names.directory)?;
        let mut random=[0_u8;16];File::open("/dev/urandom")?.read_exact(&mut random)?;
        random[6]=(random[6]&0x0f)|0x40;random[8]=(random[8]&0x3f)|0x80;
        let mut name=String::with_capacity(36);
        for (index,byte) in random.into_iter().enumerate() {
            use std::fmt::Write;
            if [4,6,8,10].contains(&index) { name.push('-'); }
            write!(&mut name,"{byte:02x}")?;
        }
        let agent=AgentId::parse(name)?;
        let fleet=files::create_directory(&data,"fleet")?;
        let agents=files::create_directory(&fleet,"agents")?;
        files::create_directory(&agents,agent.as_str())?;
        let layout=HeptaFleetRoot::parse(self.paths.data_directory.join(names.directory).join("fleet"))?.layout().agent(&agent);
        let workspace=Sha256Digest::for_bytes(&serde_json::to_vec(&(names.workspace,&self.pin,root.digest().to_string(),layout.agent_root()))?);
        let scope=HostMemoryRecoveryScopeV1 {
            principal_id:format!("{}:{}-source",self.pin.namespace,names.label),registry_owner_id:format!("{}:{}-admin",self.pin.namespace,names.label),owner_epoch:1,
            cut_owner_id:format!("{}:{}-cut",self.pin.namespace,names.label),
            independent_custody_digest:Sha256Digest::for_bytes(&serde_json::to_vec(&(names.custody,&self.pin,self.paths.custody_directory.join(names.directory)))?),
            consumer_workspace_sha256:workspace.clone(),replay_parameter_scope:root.parameter_scope(),
        };
        let identity=MemoryIdentity::new(&root,self.pin.clone(),agent.clone(),scope);
        let view=identity.view();
        let identity_floor=FileAuthorityFrontierStoreV1::create(files::create_directory(&custody,"identity-floor")?,
            format!("{}:{}-memory-identity",self.pin.namespace,names.label),identity.clone())?;
        files::write_new(&data,"IDENTITY.json",&serde_json::to_vec(&identity)?)?;
        files::write_new(&data,names.root_file,root.payload())?;
        let frontier=FileAuthorityFrontierStoreV1::create(files::create_directory(&custody,"registry-frontier")?,view.scope.registry_owner_id.clone(),AuthorityLeaseFrontier::for_empty_epoch(1)?)?;
        let clock:Arc<dyn AuthorityClock>=self.clock.clone();
        let admin=Arc::new(AuthorityLeaseRegistry::open_state_dir_with_trust(&self.paths.data_directory.join(names.directory).join("registry-state"),
            view.scope.registry_owner_id.clone(),clock.clone(),Arc::new(frontier))?);
        admin.put_lease(AuthorityLease { schema_version:1,lease_id:view.lease_id.into(),authority_epoch:1,revision:1,
            binding:host_memory_recovery_binding_v1(&layout,view.scope)?,issued_at_unix_ms:now,expires_at_unix_ms:expires },/*expected_revision*/0)?;
        let authority=Arc::new(RegistryMemoryAuthorityV1::from_registry(&layout,view.scope.clone(),admin.verifier(),clock,view.lease_id,view.lease_revision)?);
        let cut=FileAuthorityFrontierStoreV1::create(files::create_directory(&custody,"memory-current-cut")?,view.scope.cut_owner_id.clone(),MemoryCurrentCutFrontierV1::uninitialized(&layout,view.scope)?)?;
        let memory=Arc::new(HostCurrentCutMemoryV1::initialize_absent(&layout,authority,Arc::new(cut)).await?);
        self.check_current()?;
        Ok(ResearchMemoryOwnerV1 { memory,admin,access:CognitiveAccess::agent_private(agent.clone()),consumer:FederationConsumerAccess::new(agent,workspace),
            identity,_identity_floor:identity_floor,_data:data,_custody:custody })
    }

    async fn open_profile_memory(&self,root:Profile<'_>) -> Result<ResearchMemoryOwnerV1> {
        self.check_current()?;root.check_namespace(self)?;let names=root.names();
        let data=files::open_directory(&self._data,names.directory)?;
        let custody=files::open_directory(&self._custody,names.directory)?;
        let owner=format!("{}:{}-memory-identity",self.pin.namespace,names.label);
        let identity_floor=FileAuthorityFrontierStoreV1::open(files::open_directory(&custody,"identity-floor")?,owner.clone())?;
        // Trust comes from the existing independent floor, never the data JSON.
        let identity:MemoryIdentity=identity_floor.load(&owner)?;
        let view=identity.view();
        if !identity.matches(&root) || view.schema!=names.schema || view.namespace_pin!=&self.pin
            || view.root_sha256!=root.digest().to_string() || view.lease_revision!=1
            || files::read(&data,"IDENTITY.json",64*1024)?!=serde_json::to_vec(&identity)?
            || files::read(&data,names.root_file,128*1024)?!=root.payload() {
            return Err("original Memory profile identity or authored root changed".into());
        }
        let layout=HeptaFleetRoot::parse(self.paths.data_directory.join(names.directory).join("fleet"))?.layout().agent(view.agent);
        let workspace=Sha256Digest::for_bytes(&serde_json::to_vec(&(names.workspace,&self.pin,root.digest().to_string(),layout.agent_root()))?);
        if view.scope.consumer_workspace_sha256!=workspace || view.scope.replay_parameter_scope!=root.parameter_scope() {
            return Err("original Memory profile workspace or parameter family changed".into());
        }
        let clock:Arc<dyn AuthorityClock>=self.clock.clone();
        let frontier=FileAuthorityFrontierStoreV1::open(files::open_directory(&custody,"registry-frontier")?,view.scope.registry_owner_id.clone())?;
        let admin=Arc::new(AuthorityLeaseRegistry::open_state_dir_with_trust(&self.paths.data_directory.join(names.directory).join("registry-state"),
            view.scope.registry_owner_id.clone(),clock.clone(),Arc::new(frontier))?);
        let authority=Arc::new(RegistryMemoryAuthorityV1::from_registry(&layout,view.scope.clone(),admin.verifier(),clock,view.lease_id,view.lease_revision)?);
        let cut=FileAuthorityFrontierStoreV1::open(files::open_directory(&custody,"memory-current-cut")?,view.scope.cut_owner_id.clone())?;
        let memory=Arc::new(HostCurrentCutMemoryV1::open_current(&layout,authority,Arc::new(cut)).await?);
        self.check_current()?;
        Ok(ResearchMemoryOwnerV1 { access:CognitiveAccess::agent_private(view.agent.clone()),
            consumer:FederationConsumerAccess::new(view.agent.clone(),workspace),memory,admin,identity,_identity_floor:identity_floor,_data:data,_custody:custody })
    }
}

#[cfg(test)]
#[path="research_readout_memory_tests.rs"]
mod tests;
